"""Selection locked to validation, matched scoring and temporal block intervals."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from importlib.metadata import version
import json
import platform

import experiment as exp
import numpy as np
from sklearn.linear_model import Ridge
from threadpoolctl import threadpool_limits
import torch

from data import ROOT, RUNS, WEATHER, WINDOWS, load, write_json

REPORTS = RUNS / "results"
REPLICATES = 20000


def fit_job(case, window, family, variant, arm, seed):
    return case, window, family, variant, arm, seed, exp.EPOCHS


def get_fit(case, window, family, variant, arm, seed):
    job = fit_job(case, window, family, variant, arm, seed)
    return exp.validate_checkpoint(exp.checkpoint(job), job)


def validation_score(case, window, family, variant, arm):
    return float(np.mean([min(get_fit(case, window, family, variant, arm, seed)["history"])
                          for seed in exp.SEEDS]))


def select():
    destination = RUNS / "selection.json"
    if destination.exists():
        write_json(REPORTS / "seleccion-validacion.json", json.loads(destination.read_text()))
        return
    selected = {}
    for case, windows in WINDOWS.items():
        family = exp.PRIMARY[case]
        candidates = {}
        for name in exp.variants(case):
            spec = exp.spec_for(case, name)
            if spec.parent is None:
                continue
            candidates[name] = {}
            for window in windows:
                d = exp.fold(case, window)
                n, nv, _ = d["splits"]
                a = slice(n, n+nv)
                scores = {
                    "M": validation_score(case, window, family, name, "M"),
                    "control_M": validation_score(case, window, family, spec.parent, "M"),
                    "persistencia": float(np.abs(d["current"][a]-d["y"][a]).mean()),
                }
                scores["supera_ambos"] = scores["M"] < min(scores["control_M"], scores["persistencia"])
                candidates[name][window] = scores
        counts = {name: sum(x["supera_ambos"] for x in scores.values()) for name, scores in candidates.items()}
        qualified = [name for name, count in counts.items() if count >= 3]

        def rank(name):
            values = candidates[name]
            sizes = [exp.fold(case, w)["splits"][1] for w in windows]
            a = [v["M"] for v in values.values()]
            average = np.average(a, weights=None if case == "europlatano" else sizes)
            features = exp.Features(exp.fold(case, windows[0]), case, exp.spec_for(case, name))
            return float(average), features.x.shape[1], name

        winner = min(qualified, key=rank) if qualified else None
        selected[case] = {"modelo_principal": family, "segunda_arquitectura": exp.OTHER[family],
                          "candidato": winner, "criterio": "M supera M del control y persistencia en al menos 3 validaciones",
                          "ventanas_superadas": counts, "validacion": candidates}
    write_json(destination, selected)
    write_json(REPORTS / "seleccion-validacion.json", selected)


def paired_variants(case, candidate):
    chosen = {candidate, exp.spec_for(case, candidate).parent}
    return [variant for variant in exp.variants(case) if variant in chosen]


def extra_jobs(selection):
    jobs = []
    for case, info in selection.items():
        candidate = info["candidato"]
        if candidate:
            for variant in paired_variants(case, candidate):
                for window in WINDOWS[case]:
                    for arm in (("M",) if exp.spec_for(case, variant).aligned else ("S", "M")):
                        jobs.extend(fit_job(case, window, info["segunda_arquitectura"], variant, arm, seed) for seed in exp.SEEDS)
    return jobs


def reserve_jobs(selection):
    case = "europlatano"
    if case not in selection:
        return []
    candidate = selection[case]["candidato"]
    names = {"residual"}
    if candidate:
        names.add(candidate)
        if exp.spec_for(case, candidate).aligned:
            names.add(exp.spec_for(case, candidate).parent)
    return [fit_job(case, "2026", exp.PRIMARY[case], name, arm, seed)
            for name in sorted(names) for arm in (("M",) if exp.spec_for(case, name).aligned else ("S", "M"))
            for seed in exp.SEEDS]


def save_forecasts(jobs, workers):
    with ProcessPoolExecutor(max_workers=workers, initializer=exp.worker_setup) as pool:
        futures = [pool.submit(exp.evaluate, job) for job in jobs]
        for index, f in enumerate(as_completed(futures), 1):
            f.result()
            if index % 50 == 0 or index == len(jobs):
                print(f"Predicciones {index}/{len(jobs)}", flush=True)


def path_for_predict(job):
    return RUNS / "predictions" / exp.checkpoint(job).relative_to(RUNS / "fits").with_suffix(".npz")


def ridge_correction(case, window, variant):
    d = exp.fold(case, window)
    f = exp.Features(d, case, exp.spec_for(case, variant))
    x = f.x.numpy()
    delta = d["y"][:f.n]-d["current"][:f.n]
    model = Ridge(alpha=1.).fit(x[:f.n], delta)
    return np.maximum(d["current"][f.test]+model.predict(x[f.test]), 0.)


def get_group(case, family, windows, names):
    rows = {}
    for w in windows:
        d = exp.fold(case, w)
        n, nv, _ = d["splits"]
        test = slice(n+nv, None)
        block = {"y": d["y"][test], "dates": d["target"][test], "daylight": d["daytime"][test],
                 "persistence": d["current"][test], "records": {}, "forecasts": {}}
        if case == "energigran":
            block["dates"] = block["dates"]//24
        for name in names:
            spec = exp.spec_for(case, name)
            s_name = spec.parent if spec.aligned else name
            for arm, variant in (("S", s_name), ("M", name)):
                key = (variant, arm)
                if key in block["records"]:
                    continue
                records = [load(path_for_predict(fit_job(case, w, family, variant, arm, seed))) for seed in exp.SEEDS]
                for a in records:
                    np.testing.assert_array_equal(a["id"], d["example_id"][test])
                    np.testing.assert_array_equal(a["y"], d["y"][test])
                block["records"][key] = records
                block["forecasts"][key] = np.stack([r["pred"] for r in records], axis=1)
            if spec.target == "residual":
                block["forecasts"][name, "lineal"] = np.repeat(ridge_correction(case, w, name)[:, None], len(exp.SEEDS), axis=1)
        block["forecasts"]["persistencia", "P"] = np.repeat(block["persistence"][:, None], len(exp.SEEDS), axis=1)
        rows[w] = block
    return rows


def temporal_weights(dates, length, rng):
    """Sample complete calendar days in circular blocks and paired seeds."""
    start = int(dates.min())
    size = int(dates.max()-start+1)
    length = min(length, size)
    weights = np.zeros((REPLICATES, size), dtype="float64")
    indices = np.arange(REPLICATES)[:, None]
    for offset in range(0, size, length):
        start_draw = rng.integers(size, size=(REPLICATES, 1))
        sampled = (start_draw+np.arange(min(length, size-offset))) % size
        np.add.at(weights, (indices, sampled), 1)
    return weights, dates-start, size


def scores(rows, daytime=False):
    def r2_for(squared_error, target):
        variance = np.var(target)
        return float(1-squared_error.mean()/variance) if variance > 0 else None

    estimates = {}
    for name in set.intersection(*(set(w["forecasts"]) for w in rows.values())):
        errors, squares, y_values = [], [], []
        for w in rows.values():
            mask = w["daylight"] if daytime else np.ones(len(w["y"]), bool)
            if not mask.any():
                continue
            diff = w["forecasts"][name][mask]-w["y"][mask, None]
            errors.append(np.abs(diff))
            squares.append(diff**2)
            y_values.append(w["y"][mask])
        if not y_values:
            continue
        if len(rows) == 4 and next(iter(rows)).isdigit():
            mae = np.mean([e.mean() for e in errors])
            by_window = [r2_for(a, y) for a,y in zip(squares, y_values)]
            r2 = float(np.mean(by_window)) if all(v is not None for v in by_window) else None
        else:
            mae = np.concatenate(errors).mean()
            r2 = r2_for(np.concatenate(squares), np.concatenate(y_values))
        estimates["/".join(name)] = {"MAE": float(mae), "R2": r2, "n":sum(map(len,y_values))}
    return dict(sorted(estimates.items()))


def violations(rows):
    values = {}
    for key in set.intersection(*(set(w["records"]) for w in rows.values())):
        merged = {}
        for w in rows.values():
            for record in w["records"][key]:
                for suite in ("original", "revisada"):
                    if f"rule_{suite}" not in record:
                        continue
                    for j, rule in enumerate(record[f"rule_{suite}"]):
                        mask = record[f"eligible_{suite}"][:,j]
                        changes = record[f"change_{suite}"][mask,j]
                        acc = merged.setdefault(f"{suite}/{rule}", [0, 0, 0., 0, 0])
                        acc[0] += int(mask.sum())
                        acc[1] += int(record[f"failed_{suite}"][mask,j].sum())
                        acc[2] += float(np.abs(changes).sum())
                        acc[3] += int(np.count_nonzero(changes))
                        acc[4] += int(np.count_nonzero(changes < 0))
        values["/".join(key)] = {name: {"elegibles": n, "fallos": fail, "tasa": fail/n if n else None,
            "media_cambio_absoluto": delta/n if n else None, "fraccion_respuesta_no_nula": changes/n if n else None,
            "descensos": decreases, "aumentos": changes-decreases}
            for name, (n,fail,delta,changes,decreases) in sorted(merged.items())}
    return dict(sorted(values.items()))


def contrasts_for(case, selected, available):
    out = {}
    for name in selected:
        spec = exp.spec_for(case, name)
        supervised = spec.parent if spec.aligned else name
        options = [(f"{name}: M frente a S", (supervised,"S"), (name,"M")),
                   (f"{name}: M frente a persistencia", ("persistencia","P"), (name,"M"))]
        if not spec.aligned:
            options.append((f"{name}: S frente a persistencia", ("persistencia","P"), (name,"S")))
        if spec.parent:
            options.append((f"{name}: M frente a control M", (spec.parent,"M"), (name,"M")))
            if not spec.aligned:
                options.append((f"{name}: S frente a control S", (spec.parent,"S"), (name,"S")))
        if spec.target == "residual":
            options.append((f"{name}: M frente a correccion lineal", (name,"lineal"), (name,"M")))
        for label, a, b in options:
            if a in available and b in available:
                out[label] = (a, b)
    return out


def comparison_intervals(rows, contrasts, block_days, equal_windows, daytime=False):
    if not contrasts:
        return {}
    keys = list(contrasts)
    rng = np.random.default_rng(731013)
    seed_weights = rng.multinomial(len(exp.SEEDS), np.full(len(exp.SEEDS), 1/len(exp.SEEDS)),
                                   size=REPLICATES).astype("float32")/len(exp.SEEDS)
    draws, means, numbers = [], [], []
    for w in rows.values():
        mask = w["daylight"] if daytime else np.ones(len(w["y"]), bool)
        if not mask.any():
            continue
        calendar_weights, day, size = temporal_weights(w["dates"], block_days, rng)
        n_by_day = np.bincount(day[mask], minlength=size)
        denominator = calendar_weights @ n_by_day
        cached = {}
        for k in {p for pair in contrasts.values() for p in pair}:
            errors = np.abs(w["forecasts"][k][mask]-w["y"][mask,None])
            aggregated = np.zeros((size, len(exp.SEEDS)), "float64")
            np.add.at(aggregated, day[mask], errors)
            cached[k] = (aggregated, errors)
        window_draws, point = [], []
        for label in keys:
            a,b = contrasts[label]
            summed = (calendar_weights @ (cached[a][0]-cached[b][0])) * seed_weights
            window_draws.append(summed.sum(axis=1))
            point.append((cached[a][1]-cached[b][1]).mean())
        draws.append((np.stack(window_draws,1), denominator))
        means.append(np.asarray(point))
        numbers.append(int(mask.sum()))
    if not draws:
        return {}
    with np.errstate(invalid="ignore", divide="ignore"):
        if equal_windows:
            ensemble = np.stack([d/n[:,None] for d,n in draws]).mean(axis=0)
        else:
            ensemble = np.sum([d for d,_ in draws],axis=0)/np.sum([n for _,n in draws],axis=0)[:,None]
    point = np.average(means, weights=None if equal_windows else numbers, axis=0)
    result = {}
    for i,key in enumerate(keys):
        x = ensemble[:,i]
        valid = x[np.isfinite(x)]
        tail = .05/(2*len(keys))
        result[key] = {"ganancia_mae": float(point[i]), "ic": np.quantile(valid, [tail,1-tail]).tolist()
              if len(valid) >= .99*REPLICATES else None, "replicas_validas":len(valid),
              "familia":len(keys), "bloque_dias":block_days}
    return result


def weather_metrics():
    summaries = {}
    for window in WINDOWS["energigran"]:
        d = exp.fold("energigran", window)
        n,nv,_ = d["splits"]
        orig = d["columns"].tolist()
        s = slice(n+nv, None)
        result = {}
        for col, field in enumerate(WEATHER):
            measured = d["weather_observed_target"][s,col]
            ref = d["x"][s,orig.index(field)]
            local = d["wx_forecast"][s,col]
            for label, mask in (("total",np.ones(len(measured),bool)), ("diurno",d["daytime"][s])):
                keep = np.isfinite(measured) & np.isfinite(ref) & np.isfinite(local) & mask
                result[f"{field}/{label}"] = {
                    "n":int(keep.sum()), "local_mae":float(np.abs(local[keep]-measured[keep]).mean()) if keep.any() else None,
                    "persistencia_mae":float(np.abs(ref[keep]-measured[keep]).mean()) if keep.any() else None,
                    "fallback":int(d["wx_fallback"][s,col][keep].sum())}
        summaries[window] = result
    write_json(REPORTS/"ablation-05"/"meteorologia.json", summaries)


def aggregate(selection, include_secondary=True):
    REPORTS.mkdir(exist_ok=True)
    results = {}
    for case, windows in WINDOWS.items():
        primary = exp.PRIMARY[case]
        info = selection[case]
        names = exp.variants(case)
        rows = get_group(case, primary, windows, names)
        contrasts = contrasts_for(case, names, next(iter(rows.values()))["forecasts"])
        length = 56 if case == "europlatano" else 7
        case_result = {"arquitectura":primary, "mae_r2":scores(rows), "reglas":violations(rows),
                       "contrastes":comparison_intervals(rows,contrasts,length,case=="europlatano"),
                       "por_ventana":{w:scores({w:block}) for w,block in rows.items()}}
        if case == "energigran":
            case_result["diurno"] = scores(rows, daytime=True)
            case_result["contrastes_diurnos"] = comparison_intervals(rows,contrasts,length,False,daytime=True)
        if include_secondary and info["candidato"]:
            family = info["segunda_arquitectura"]
            secondary = paired_variants(case, info["candidato"])
            sr = get_group(case,family,windows,secondary)
            sc = contrasts_for(case,[info["candidato"]],next(iter(sr.values()))["forecasts"])
            case_result["segunda_arquitectura"] = {"arquitectura":family, "mae_r2":scores(sr),
                  "contrastes":comparison_intervals(sr,sc,length,case=="europlatano"), "reglas":violations(sr)}
        results[case] = case_result
    if "europlatano" in selection:
        case = "europlatano"
        names = sorted({job[3] for job in reserve_jobs(selection)})
        reserve = get_group(case,exp.PRIMARY[case],("2026",),names)
        contrasts = contrasts_for(case,names,next(iter(reserve.values()))["forecasts"])
        block = reserve["2026"]
        per_date = {}
        for date in np.unique(block["dates"]):
            mask = block["dates"] == date
            per_date[str(np.datetime64(int(date),"D"))] = {label:float(
                (np.abs(block["forecasts"][a][mask]-block["y"][mask,None])
                -np.abs(block["forecasts"][b][mask]-block["y"][mask,None])).mean())
                for label,(a,b) in contrasts.items()}
        results["reserva_2026"] = {"muestra":"reserva temporal corta sin ajuste posterior",
            "n_fechas":len(per_date), "ganancias_por_fecha":per_date, "mae_r2":scores(reserve),
            "reglas":violations(reserve),
            "contrastes_7_dias":comparison_intervals(reserve,contrasts,7,False),
            "contrastes_14_dias":comparison_intervals(reserve,contrasts,14,False)}
    write_json(REPORTS/"metricas.json", results)
    for pilot in range(1,7):
        group = {}
        for case in WINDOWS:
            names = [name for name in exp.variants(case) if exp.spec_for(case,name).pilot==pilot]
            if names:
                case_data = results[case]
                arms = set(names) | {exp.spec_for(case, name).parent for name in names}
                group[case] = {"mae_r2":{k:v for k,v in case_data["mae_r2"].items()
                      if k.split("/")[0] in arms or k=="persistencia/P"},
                      "contrastes":{k:v for k,v in case_data["contrastes"].items() if k.split(":")[0] in names},
                      "reglas":{k:v for k,v in case_data["reglas"].items() if k.split("/")[0] in arms}}
                if case == "energigran":
                    group[case]["diurno"] = {k:v for k,v in case_data["diurno"].items()
                         if k.split("/")[0] in arms or k=="persistencia/P"}
                    group[case]["contrastes_diurnos"] = {k:v for k,v in case_data["contrastes_diurnos"].items()
                         if k.split(":")[0] in names}
        if group:
            write_json(REPORTS/f"ablation-{pilot:02}"/"metricas.json", group)
    if "energigran" in WINDOWS:
        weather_metrics()
    print("Métricas de los seis pilotos y reserva guardadas", flush=True)


def verify(jobs):
    inits = {}
    groups = {}
    fold_metadata = {}
    checkpoint_protocols = set()
    for job in jobs:
        case, window, family, variant, arm, seed, _ = job
        fit = exp.validate_checkpoint(exp.checkpoint(job), job)
        checkpoint_protocols.add(fit["protocol"])
        fold_key = f"{case}/{window}"
        metadata = {"sha256": fit["data_sha256"], "train_validation_test": exp.fold(case,window)["splits"].tolist()}
        if fold_metadata.setdefault(fold_key, metadata) != metadata:
            raise ValueError(f"Data changed for {fold_key}")
        assert fit["selected_epoch"] == int(np.argmin(fit["history"]))+1
        key = (case,window,family,variant,seed)
        if inits.setdefault(key,fit["initial_sha256"]) != fit["initial_sha256"]:
            raise ValueError(f"Mismatch in paired weights {key}")
        if exp.spec_for(case, variant).aligned:
            parent = exp.spec_for(case,variant).parent
            initial_s = get_fit(case,window,family,parent,"S",seed)["initial_sha256"]
            if initial_s != fit["initial_sha256"]:
                raise ValueError(f"Mismatch in initial weights between revised M and parent S: {key}")
        d = exp.fold(case,window)
        n,nv,nt = d["splits"]
        pred = load(path_for_predict(job))
        test = slice(n+nv,None)
        np.testing.assert_array_equal(pred["id"],d["example_id"][test])
        np.testing.assert_array_equal(pred["y"],d["y"][test])
        if len(pred["pred"]) != nt or not np.isfinite(pred["pred"]).all():
            raise ValueError("Missing or nonfinite predictions")
        for suite in ("original","revisada"):
            change_key = f"change_{suite}"
            if change_key not in pred:
                continue
            if not np.isfinite(pred[change_key]).all():
                raise ValueError("Missing or nonfinite perturbation response")
            if np.any(pred[f"failed_{suite}"] & ~pred[f"eligible_{suite}"]):
                raise ValueError("Ineligible violation")
        if seed == exp.SEEDS[0]:
            f = exp.Features(d,case,exp.spec_for(case,variant))
            net = exp.Network(family,f)
            net.load_state_dict(fit["state"])
            # Match the evaluation batch size to reconstruct the same forward pass.
            i = slice(n+nv,n+nv+1024)
            sample = exp.predict(net,f,f.x[i],f.anchor[i])[:64]
            np.testing.assert_allclose(sample,pred["pred"][:64],
                                       atol=2e-4 if case=="europlatano" else 1e-4, rtol=1e-5)
        groups.setdefault((case,window,family,variant,arm), []).append(
            float(np.abs(pred["pred"]-d["y"][test]).mean()))
    result = {"ajustes_clasificados":len(jobs), "grupos":len(groups),
              "protocolo_sha256":exp.source_fingerprint(), "particiones":fold_metadata,
              "protocolos_de_los_checkpoints":sorted(checkpoint_protocols),
              "versiones":{"python":platform.python_version(), **{
                  name:version(name) for name in ("numpy","pandas","scikit-learn","torch")}},
              "comprobaciones":["particiones y huellas","inicialización S/M","época elegida",
               "predicciones en las mismas filas","64 predicciones reconstruidas por brazo para la primera semilla"],
              "MAE_por_semilla":{"/".join(k):v for k,v in sorted(groups.items())}}
    write_json(REPORTS/"verificacion.json",result)


def main(workers, replay=False):
    from data import design
    select()
    selection = json.loads((RUNS/"selection.json").read_text())
    additional, reserve = extra_jobs(selection), reserve_jobs(selection)
    if additional and not replay:
        exp.run_jobs(additional, workers, "segunda-arquitectura")
    if reserve and not replay:
        if not exp.design_path("europlatano","2026").exists():
            design("europlatano",reserve=True)
        exp.run_jobs(reserve, workers, "reserva-2026")
    jobs = exp.primary_jobs() + additional + reserve
    save_forecasts(jobs,workers)
    torch.set_num_threads(1)
    threadpool_limits(limits=1)
    verify(jobs)
    aggregate(selection)
    import report
    report.render()
    write_json(RUNS/"completion.json",{"state":"completado","ajustes":len(jobs)})


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--replay", action="store_true", help="Use completed fits without retraining")
    args = parser.parse_args()
    main(args.workers, args.replay)
