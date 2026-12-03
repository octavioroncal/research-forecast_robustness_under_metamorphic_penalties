"""Test the time boundaries, missingness and signed residual forecasts."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
import pandas as pd
import torch

from data import WINDOWS, hourly_lag, impute, profile_history, weather_origin_forecasts, WEATHER
from experiment import Features, Network, PRIMARY, fold, predict, spec_for
import analysis
import experiment


class Checks(unittest.TestCase):
    def test_lag_uses_timestamp_and_leaves_gap(self):
        series = pd.Series([2.,8.], index=[10,12])
        np.testing.assert_array_equal(hourly_lag(series,[11,12,13],1), [2.,np.nan,8.])

    def test_history_uses_prior_profile_dates_only(self):
        idx = pd.MultiIndex.from_tuples([(1,10),(1,25),(1,30),(2,21)])
        table = pd.Series([2.,4.,100.,90.],index=idx)
        result = profile_history(table,np.array([30,21]),np.array([1,2]))
        np.testing.assert_array_equal(result[0],[3.,3.,2.,2.,5.])
        np.testing.assert_array_equal(result[1],[np.nan,np.nan,0.,0.,np.nan])

    def test_imputation_cannot_see_query_medians(self):
        train = np.array([[2.],[4.],[np.nan]])
        query = np.array([[np.nan],[100.]])
        values, missing = impute(train,query)
        np.testing.assert_array_equal(values,[[3.],[100.]])
        np.testing.assert_array_equal(missing,[[True],[False]])

    def test_weather_latest_target_before_origin(self):
        dates = pd.date_range("2024-05-01",periods=24*65,freq="h")
        hours = dates.to_numpy(dtype="datetime64[h]").astype(int)
        raw = pd.DataFrame({WEATHER[0]:np.arange(len(hours))%25.,
                            WEATHER[1]:20+np.arange(len(hours))%15.},index=hours)
        predictions, fallback, last = weather_origin_forecasts(raw)
        self.assertTrue((last < hours[:,None]).all())
        cut = dates[24*40].to_datetime64().astype("datetime64[h]").astype(int)
        raw.loc[raw.index > cut, WEATHER[0]] += 999
        changed, _, _ = weather_origin_forecasts(raw)
        np.testing.assert_allclose(predictions[hours <= cut],changed[hours <= cut])
        self.assertTrue(fallback[:24].all())

    def test_paired_folds_and_zero_correction(self):
        torch.set_num_threads(1)
        counts = {}
        for case, windows in WINDOWS.items():
            counts[case] = 0
            for window in windows:
                d = fold(case,window)
                n,nv,nt = d["splits"]
                assert d["target"][:n].max() < d["origin"][n:n+nv].min()
                assert d["target"][n:n+nv].max() < d["origin"][n+nv:].min()
                assert len(np.unique(d["example_id"])) == len(d["y"])
                counts[case] += nt
                f = Features(d,case,spec_for(case,"residual"))
                net = Network(PRIMARY[case],f)
                subset = slice(n+nv,n+nv+64)
                out = predict(net,f,f.x[subset],f.anchor[subset])
                np.testing.assert_allclose(out,d["current"][subset],rtol=6e-8)
        self.assertEqual(counts,{"europlatano":64760,"energigran":2617})

    def test_area_link_updates_persistence_anchor(self):
        d = fold("europlatano","2022")
        f = Features(d,"europlatano",spec_for("europlatano","reglas_revisadas"))
        ids = np.arange(20)
        changed, anchor, eligible = f.transform(ids,("Area","linked"),1.3,torch.zeros(20))
        torch.testing.assert_close(anchor,1.3*f.anchor[ids])
        assert eligible.any()
        for name in ("Area","current","mediana28","mediana84"):
            col = f.positions[name]
            raw = changed[:,col]*f.span[col]+f.low[col]
            expected = torch.where(f.missing[ids,col],f.filled[ids,col],1.3*f.filled[ids,col])
            torch.testing.assert_close(raw,expected,rtol=1e-5,atol=1e-4)

    def test_training_evaluation_and_intervals_on_a_small_fold(self):
        from data import save

        case, window, family = "energigran", "2024-10", "kan"
        original = fold(case,window)
        n, nv, _ = original["splits"]
        rows = np.r_[np.arange(64), n + np.arange(32), n+nv + np.arange(48)]
        sample = {key: value[rows] if value.shape and len(value) == len(original["y"]) else value
                  for key,value in original.items()}
        sample["splits"] = np.array([64,32,48])
        with TemporaryDirectory() as temp:
            root = Path(temp)
            with (
                patch.object(experiment, "RUNS", root),
                patch.object(analysis, "RUNS", root),
                patch.object(experiment, "EPOCHS", 1),
                patch.object(experiment, "SEEDS", (7, 21)),
                patch.object(analysis, "REPLICATES", 1000),
            ):
                save(experiment.design_path(case,window),**sample)
                experiment.fold.cache_clear()
                for variant, arm in (("prevision_meteo","S"),("prevision_meteo","M"),("reglas_revisadas","M")):
                    for seed in experiment.SEEDS:
                        job = analysis.fit_job(case,window,family,variant,arm,seed)
                        experiment.fit_one(job)
                        experiment.evaluate(job)
                names = ("prevision_meteo","reglas_revisadas")
                group = analysis.get_group(case,family,(window,),names)
                contrasts = analysis.contrasts_for(case,names,group[window]["forecasts"])
                intervals = analysis.comparison_intervals(group,contrasts,1,False)
                self.assertIn("reglas_revisadas: M frente a S",intervals)
                self.assertTrue(all(x["replicas_validas"]==1000 for x in intervals.values()))
                rules = analysis.violations(group)
                self.assertIn("revisada/Infecar.radiation_forecast@1.2",rules["reglas_revisadas/M"])
                experiment.fold.cache_clear()


if __name__=="__main__":
    unittest.main()
