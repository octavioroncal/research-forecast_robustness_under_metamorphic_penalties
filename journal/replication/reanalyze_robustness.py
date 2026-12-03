"""Reanalyse matched rule checks on frozen predictions without fitting models."""

import argparse
import json
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

from analysis import REPLICATES, comparison_intervals, fit_job, path_for_predict, scores, temporal_weights
from data import RUNS, WINDOWS, digest, load, write_json
from experiment import SEEDS, spec_for


OUTPUT = "reanalisis-robustez.json"
RESAMPLE_SEED = 731013
CHANGE_QUANTILES = (5, 25, 50, 75, 95)
ARMS = ("S", "M")


def read_designs(run, case, windows, inventory):
    designs = {}
    for window in windows:
        path = run / "data" / case / f"{window}.npz"
        evidence = inventory[f"{case}/{window}"]
        if digest(path) != evidence["sha256"]:
            raise ValueError(f"Frozen design differs from verification inventory: {path}")
        with np.load(path, allow_pickle=False) as data:
            designs[window] = {key: data[key] for key in
                               ("splits", "example_id", "origin", "target", "y", "daytime", "current")}
        if designs[window]["splits"].tolist() != evidence["train_validation_test"]:
            raise ValueError(f"Unexpected split sizes: {path}")
    return designs


def chronology(case, designs):
    unit = "h" if case == "energigran" else "D"
    views, ranges = {}, {}
    for window, data in designs.items():
        train, validation, _ = data["splits"]
        end_validation = train + validation
        indices = {"train": slice(0, train), "validation": slice(train, end_validation),
                   "test": slice(end_validation, None)}
        split = {name: {key: data[key][rows] for key in ("example_id", "origin", "target")}
                 for name, rows in indices.items()}
        views[window] = split
        ranges[window] = {}
        for name, part in split.items():
            ranges[window][name] = {"observations": len(part["example_id"])}
            for field in ("origin", "target"):
                values = part[field]
                ranges[window][name][field] = [
                    str(np.datetime64(int(bound), unit)) for bound in (values.min(), values.max())
                ]
        if (split["train"]["target"].max() >= split["validation"]["origin"].min() or
                split["validation"]["target"].max() >= split["test"]["origin"].min()):
            raise ValueError(f"Split purge failed for {case}/{window}")
    overlaps = []
    windows = list(views)
    for index, earlier in enumerate(windows):
        test = views[earlier]["test"]
        for later in windows[index+1:]:
            validation = views[later]["validation"]
            overlap = np.intersect1d(test["example_id"], validation["example_id"]).size
            overlaps.append({"test_window": earlier, "validation_window": later,
                             "shared_identifiers": int(overlap)})
    return {"date_unit": unit, "splits": ranges, "test_to_later_validation": overlaps}


def load_group(case, family, variants, designs, suites):
    group = {}
    for window, design in designs.items():
        train, validation, _ = design["splits"]
        test = slice(train + validation, None)
        target = design["target"][test]
        dates = target // 24 if case == "energigran" else target
        if np.unique(design["example_id"][test]).size != len(target):
            raise ValueError(f"Repeated test identifier in {case}/{window}")
        tolerance = float(.01 * np.diff(np.percentile(design["y"][train:train+validation], [25, 75]))[0])
        entry = {"dates": dates, "y": design["y"][test], "daylight": design["daytime"][test],
                 "tolerance": tolerance, "records": {}, "forecasts": {}}
        expected = {"id": design["example_id"][test], "y": entry["y"], "target": target,
                    "daytime": entry["daylight"], "persistence": design["current"][test]}
        for arm, variant in variants.items():
            records = []
            for seed in SEEDS:
                path = path_for_predict(fit_job(case, window, family, variant, arm, seed))
                record = load(path)
                for key, values in expected.items():
                    np.testing.assert_array_equal(record[key], values, err_msg=f"{path}: {key}")
                if record["pred"].shape != target.shape or not np.isfinite(record["pred"]).all():
                    raise ValueError(f"Missing or non-finite forecast: {path}")
                for suite in suites:
                    rules = record[f"rule_{suite}"]
                    eligible, failed, delta = (record[f"{key}_{suite}"] for key in
                                               ("eligible", "failed", "change"))
                    if (len(rules) != len(set(rules)) or eligible.shape != (len(target), len(rules)) or
                            eligible.shape != failed.shape or eligible.shape != delta.shape or
                            eligible.dtype != bool or failed.dtype != bool or
                            np.any(failed & ~eligible) or not np.isfinite(delta).all()):
                        raise ValueError(f"Invalid rule checks: {path}/{suite}")
                records.append(record)
            entry["records"][arm] = records
            entry["forecasts"][variant, arm] = np.stack([r["pred"] for r in records], axis=1)
        reference = entry["records"]["S"][0]
        for suite in suites:
            for arm in ARMS:
                for record in entry["records"][arm]:
                    for key in ("rule", "eligible"):
                        field = f"{key}_{suite}"
                        np.testing.assert_array_equal(record[field], reference[field],
                                                      err_msg=f"{case}/{window}/{family}: {field}")
        group[window] = entry
    return group


def change_distribution(values):
    total = values.size
    signed_counts = {"decreases": int((values < 0).sum()), "ties": int((values == 0).sum()),
                     "increases": int((values > 0).sum())}
    return {"counts": signed_counts,
            "fractions": {key: count / total if total else None for key, count in signed_counts.items()},
            "quantiles_Wh": dict(zip(map(str, CHANGE_QUANTILES),
                                     np.percentile(values, CHANGE_QUANTILES).tolist())) if total else None,
            "mean_absolute_change_Wh": float(np.abs(values).mean()) if total else None}


def observations_by_day(dates, eligibility, failures):
    days, codes = np.unique(dates, return_inverse=True)
    daily = np.zeros((len(days), len(SEEDS), 3), dtype=np.int64)
    values = np.stack([eligibility.sum(axis=2), *(a.sum(axis=2) for a in failures)], axis=2)
    np.add.at(daily, codes, values)
    return days, daily


def gain(draws):
    eligible, s, m = draws.T
    valid = eligible > 0
    return 100 * (s[valid] - m[valid]) / eligible[valid]


def bootstrap(windows, block_days):
    rng = np.random.default_rng(RESAMPLE_SEED)
    seed_weights = rng.multinomial(len(SEEDS), np.full(len(SEEDS), 1 / len(SEEDS)), size=REPLICATES)
    pooled = np.zeros((REPLICATES, 3))
    by_window = {}

    def summarize(draws):
        effects = gain(draws)
        return {"ci95": np.percentile(effects, [2.5, 97.5]).tolist()
                if len(effects) >= .99 * REPLICATES else None,
                "valid_replicates": len(effects)}

    for window, (dates, daily) in windows.items():
        weights, offsets, _ = temporal_weights(dates, block_days, rng)
        sampled = (weights[:, offsets] @ daily.reshape(len(dates), -1)).reshape(-1, len(SEEDS), 3)
        draws = np.einsum("rsk,rs->rk", sampled, seed_weights)
        by_window[window] = summarize(draws)
        pooled += draws
    return {"pooled": summarize(pooled), "by_window": by_window}


def failure_counts(eligible, s, m):
    return {"checks": eligible, "failures": {"S": s, "M": m},
            "rates_percent": {arm: 100 * count / eligible if eligible else None
                              for arm, count in zip(ARMS, (s, m))},
            "reduction_pp": 100 * (s - m) / eligible if eligible else None}


def summarize_scope(group, variants, suite, block_lengths, *, daylight=False, radiation=False,
                    area_diagnostic=False):
    first = next(iter(group.values()))
    rules = first["records"]["S"][0][f"rule_{suite}"]
    for entry in group.values():
        np.testing.assert_array_equal(entry["records"]["S"][0][f"rule_{suite}"], rules)
    by_tolerance = ("validation_iqr", "zero") if radiation else ("validation_iqr",)
    rule_counts = {kind: np.zeros((3, len(rules)), dtype=np.int64) for kind in by_tolerance}
    daily = {kind: {} for kind in by_tolerance}
    signed = {arm: [[] for _ in rules] for arm in ARMS}
    unique_by_rule = np.zeros(len(rules), dtype=np.int64)
    unique_observations = 0
    scored_observations = 0
    tolerance_by_window = {}
    area_zero = {key: 0 for key in ("S_zero_base_and_follow", "M_zero_base_and_follow",
                                   "S_positive_M_zero_base_with_positive_target",
                                   "S_positive_M_zero_base_reduction",
                                   "both_positive_base_checks", "both_positive_base_S_failures",
                                   "both_positive_base_M_failures")}
    for window, entry in group.items():
        def stack(arm, field):
            return np.stack([record[f"{field}_{suite}"] for record in entry["records"][arm]], axis=1)

        mask = stack("S", "eligible")
        if daylight:
            mask &= entry["daylight"][:, None, None]
        scored_observations += int(entry["daylight"].sum()) if daylight else len(mask)
        unique_observations += int(mask.any(axis=(1, 2)).sum())
        unique_by_rule += mask.any(axis=1).sum(axis=0)
        tolerance = entry["tolerance"]
        tolerance_by_window[window] = tolerance
        conventional = tuple(stack(arm, "failed") & mask for arm in ARMS)
        observed = {"validation_iqr": conventional}
        if radiation:
            changes = [stack(arm, "change") for arm in ARMS]
            observed["zero"] = tuple((delta < 0) & mask for delta in changes)
            for arm, delta, failures in zip(ARMS, changes, conventional):
                np.testing.assert_array_equal((delta < -tolerance) & mask, failures,
                                              err_msg=f"Reconstructed radiation checks: {arm}/{window}")
                for index in range(len(rules)):
                    signed[arm][index].append(delta[:, :, index][mask[:, :, index]])
        if area_diagnostic:
            area = np.char.startswith(rules, "Area@")
            base = [entry["forecasts"][variants[arm], arm] for arm in ARMS]
            area_mask = mask[:, :, area]
            for arm, pred in zip(ARMS, base):
                zero = (pred == 0)[:, :, None] & (stack(arm, "change")[:, :, area] == 0)
                area_zero[f"{arm}_zero_base_and_follow"] += int((zero & area_mask).sum())
            s_fail, m_fail = [check[:, :, area] for check in conventional]
            base_s, base_m = base
            discordant = ((base_s > 0) & (base_m == 0) & (entry["y"][:, None] > 0))[:, :, None] & area_mask
            both_positive = ((base_s > 0) & (base_m > 0))[:, :, None] & area_mask
            area_zero["S_positive_M_zero_base_with_positive_target"] += int(discordant.sum())
            area_zero["S_positive_M_zero_base_reduction"] += int((s_fail & discordant).sum()
                                                                 - (m_fail & discordant).sum())
            area_zero["both_positive_base_checks"] += int(both_positive.sum())
            area_zero["both_positive_base_S_failures"] += int((s_fail & both_positive).sum())
            area_zero["both_positive_base_M_failures"] += int((m_fail & both_positive).sum())

        for kind, failures in observed.items():
            rule_counts[kind] += np.stack([mask.sum(axis=(0, 1)), *(check.sum(axis=(0, 1)) for check in failures)])
            daily[kind][window] = observations_by_day(entry["dates"], mask, failures)
    summary = {"eligible_observations": unique_observations, "scored_observations": scored_observations,
               "tolerance_by_window": tolerance_by_window}
    for kind in by_tolerance:
        counts = rule_counts[kind]
        summary[kind] = {
            "pooled": failure_counts(*map(int, counts.sum(axis=1))),
            "by_rule": {rule: failure_counts(*map(int, values)) for rule, values in zip(rules, counts.T)},
            "by_window": {w: failure_counts(*map(int, values.sum(axis=(0, 1))))
                          for w, (_, values) in daily[kind].items()},
            "intervals": {str(length): bootstrap(daily[kind], length) for length in block_lengths},
        }
    if radiation:
        summary["response_by_rule"] = {
            rule: {"eligible_hours": int(unique_by_rule[i]),
                   "eligible_checks": int(rule_counts["validation_iqr"][0, i]),
                   **{arm: change_distribution(np.concatenate(signed[arm][i])) for arm in ARMS}}
            for i, rule in enumerate(rules)
        }
        summary["flat_control"] = {"failures": 0, "eligible_checks": int(rule_counts["validation_iqr"][0].sum()),
                                   "change_Wh": 0, "base_forecast": "S"}
    if area_diagnostic:
        summary["area_zero_diagnostic"] = area_zero
    return summary


def reconcile(summary, frozen, variants, suite):
    rules = summary["validation_iqr"]["by_rule"]
    for arm, variant in variants.items():
        archived = {key.split("/", 1)[1]: counts for key, counts in frozen["reglas"][f"{variant}/{arm}"].items()
                    if key.startswith(f"{suite}/")}
        if archived.keys() != rules.keys():
            raise ValueError(f"Failed to reproduce archived rule inventory: {variant}/{arm}/{suite}")
        for rule, counts in rules.items():
            expected = archived[rule]
            if (counts["checks"], counts["failures"][arm]) != (expected["elegibles"], expected["fallos"]):
                raise ValueError(f"Failed to reproduce archived checks: {variant}/{arm}/{suite}/{rule}")


def summarize_model(case, group, variants, frozen, lengths, diagnostics=False):
    suites = ("revisada",) if case == "energigran" else ("original", "revisada")
    output = {"variants": variants, "evaluation": {}}
    for suite in suites:
        summary = summarize_scope(group, variants, suite, lengths, radiation=case == "energigran",
                                  area_diagnostic=diagnostics and suite == "original")
        reconcile(summary, frozen, variants, suite)
        output["evaluation"][suite] = summary
    accuracy = scores(group)
    accuracy_arms = {arm: accuracy[f"{variant}/{arm}"]["MAE"] for arm, variant in variants.items()}
    for arm, variant in variants.items():
        if not np.isclose(accuracy_arms[arm], frozen["mae_r2"][f"{variant}/{arm}"]["MAE"], rtol=0, atol=1e-10):
            raise ValueError(f"Failed to reproduce archived MAE: {variant}/{arm}")
    output["mae"] = {"all": accuracy_arms}
    if case == "energigran":
        output["evaluation"]["revisada_daylight"] = summarize_scope(
            group, variants, "revisada", lengths, daylight=True, radiation=True)
        daylight = scores(group, daytime=True)
        output["mae"]["daylight"] = {arm: daylight[f"{variant}/{arm}"]["MAE"]
                                     for arm, variant in variants.items()}
        key = f"{variants['M']}: M frente a S"
        contrast = frozen.get("contrastes_diurnos", {}).get(key)
        if contrast is None:
            pair = tuple((variants[arm], arm) for arm in ARMS)
            contrast = comparison_intervals(group, {key: pair}, lengths[0], False, daytime=True)[key]
        output["mae_gain"] = {"all": frozen["contrastes"][key], "daylight": contrast}
        output["evaluation"]["revisada"]["flat_control"]["base_mae_Wh"] = accuracy_arms["S"]
        output["evaluation"]["revisada_daylight"]["flat_control"]["base_mae_Wh"] = output["mae"]["daylight"]["S"]
    return output


def main(output):
    results = RUNS / "results"
    selection = json.loads((results / "seleccion-validacion.json").read_text())
    metrics = json.loads((results / "metricas.json").read_text())
    inventory = json.loads((results / "verificacion.json").read_text())["particiones"]
    report = {}
    for case, windows in WINDOWS.items():
        info = selection[case]
        candidate = info["candidato"]
        if candidate is None:
            raise ValueError(f"No selected configuration in {case}")
        spec = spec_for(case, candidate)
        variants = {"S": spec.parent if spec.aligned else candidate, "M": candidate}
        has_reserve = case == "europlatano"
        designs = read_designs(RUNS, case, (*windows, "2026") if has_reserve else windows, inventory)
        lengths = (56,) if has_reserve else (7,)
        suites = ("original", "revisada") if has_reserve else ("revisada",)
        families = {info["modelo_principal"]: metrics[case],
                    info["segunda_arquitectura"]: metrics[case]["segunda_arquitectura"]}
        report[case] = {"chronology": chronology(case, designs), "models": {},
                        "sampling": {"replicates": REPLICATES, "seed": RESAMPLE_SEED, "coverage": "95% pointwise"}}
        historical = {window: designs[window] for window in windows}
        for family, reference in families.items():
            group = load_group(case, family, variants, historical, suites)
            report[case]["models"][family] = summarize_model(
                case, group, variants, reference, lengths, diagnostics=has_reserve and family == "kan")
            print(f"{case}/{family}: archived checks and MAE reconciled", flush=True)
        if has_reserve:
            group = load_group(case, info["modelo_principal"], variants, {"2026": designs["2026"]}, suites)
            reference = metrics["reserva_2026"]
            reserve = summarize_model(case, group, variants, reference, (7, 14))
            reserve["target_dates"] = int(np.unique(group["2026"]["dates"]).size)
            if reserve["target_dates"] != reference["n_fechas"]:
                raise ValueError("Failed to reproduce archived reserve dates")
            report["reserva_2026"] = reserve
            print("Europlátano/2026: archived checks and MAE reconciled", flush=True)
    write_json(output, report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=RUNS / "results" / OUTPUT)
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        main(args.output)
