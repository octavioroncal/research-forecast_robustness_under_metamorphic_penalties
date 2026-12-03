"""Hourly origin/target pairs, purged monthly windows, and exact kNN coverage for Energigran."""

from __future__ import annotations

import argparse
import calendar as gregorian
import csv
import hashlib
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.spatial.distance import cdist

BASE = Path(__file__).resolve().parents[1]
INPUT = BASE / "inputs" / "energigran"
SOURCE = INPUT / "data" / "energigran.tsv"
DESIGN = BASE / "results" / "design"
X_COLUMNS = ["cellTemperature", "Infecar.temperature", "Infecar.radiation", "grid", "consumption"]
CALENDAR_COLUMNS = ["sin_hour", "cos_hour", "sin_year", "cos_year"]
MONTHS = ("2024-10", "2024-11", "2024-12", "2025-01")
HORIZON = 24
K = 20
RADIATION_FLOOR = 10.0
SOURCE_SHA256 = "231cd7516cf97f14166e1d0feae3d62788c364d948868269753dcea631fdd335"
ZONE_NAMES = ("dense", "intermediate", "sparse")
RAD_NAMES = ("residual", "low", "middle", "high")
CLOCK_NAMES = ("night_clock", "shoulder", "day_clock")


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def check_inputs():
    for line in (INPUT / "checksums.sha256").read_text().splitlines():
        expected, name = line.split(maxsplit=1)
        if sha(INPUT / name) != expected:
            raise ValueError(f"Input manifest mismatch for {name}")
    if sha(SOURCE) != SOURCE_SHA256:
        raise ValueError("Input table differs from source package checksums.txt")


def write_json(path, payload):
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


def save_arrays(name, **arrays):
    path = DESIGN / name
    tmp = path.with_suffix(".partial.npz")
    np.savez_compressed(tmp, **arrays)
    tmp.replace(path)


def load_arrays(name):
    with np.load(DESIGN / name, allow_pickle=False) as archive:
        return {key: archive[key] for key in archive.files}


def iso_hour(values):
    return np.char.add(np.asarray(values).astype("datetime64[h]").astype(str), ":00Z")


def calendar_phases(hours):
    t = np.asarray(hours).astype("datetime64[h]")
    start = t.astype("datetime64[Y]")
    stop = start + np.timedelta64(1, "Y")
    annual = (t - start).astype("timedelta64[h]").astype(float) / (
        stop.astype("datetime64[h]") - start.astype("datetime64[h]")
    ).astype(float)
    return np.asarray(hours) % 24 / 24, annual


def calendar_encoding(hours):
    hour, year = calendar_phases(hours)
    return np.column_stack((np.sin(2*np.pi*hour), np.cos(2*np.pi*hour),
                            np.sin(2*np.pi*year), np.cos(2*np.pi*year)))


def create_pairs():
    data = pd.read_csv(SOURCE, sep="\t", float_precision="round_trip")
    timestamps = pd.to_datetime(data["instant"], utc=True).dt.tz_localize(None)
    if timestamps.duplicated().any() or not timestamps.is_monotonic_increasing:
        raise ValueError("Chronological unique source hours are required")
    if not (timestamps == timestamps.dt.floor("h")).all():
        raise ValueError("A source timestamp is off the hourly grid")
    stamps = timestamps.to_numpy(dtype="datetime64[h]").astype(np.int64)
    x = data[X_COLUMNS].to_numpy(dtype=np.float64)
    generation = data["generation"].to_numpy(dtype=np.float64)
    if not np.isfinite(generation).all():
        raise ValueError("The source contains missing generation")
    finite_x = np.isfinite(x).all(axis=1)
    future_row = pd.Index(stamps).get_indexer(stamps + HORIZON)
    source_row = np.flatnonzero(finite_x & (future_row >= 0))
    future_row = future_row[source_row]
    source_hour = stamps[source_row]
    target_hour = stamps[future_row]
    save_arrays("pairs.npz", source_hour=source_hour, target_hour=target_hour,
                x=x[source_row], y=generation[future_row], generation_t=generation[source_row],
                source_row=source_row, target_row=future_row, x_columns=np.asarray(X_COLUMNS),
                calendar=calendar_encoding(source_hour), calendar_columns=np.asarray(CALENDAR_COLUMNS),
                example_id=np.char.add("energigran:", iso_hour(source_hour)), source_sha256=SOURCE_SHA256)
    return {
        "source_rows": len(stamps), "source_first": str(iso_hour(stamps[0])),
        "source_last": str(iso_hour(stamps[-1])), "source_period_expected_hours": int(np.ptp(stamps)+1),
        "absent_hourly_timestamps": int(np.ptp(stamps)+1-len(stamps)), "duplicate_timestamps": 0,
        "incomplete_issuing_hours": int((~finite_x).sum()),
        "complete_origins_without_exact_future_record": int(finite_x.sum()-len(source_row)),
        "eligible_pairs": len(source_row),
        "target_rows_with_incomplete_future_meteorology_retained": int((~finite_x[future_row]).sum()),
        "exact_zero_radiation_source_hours": int(np.count_nonzero(x[:, 2] == 0)),
    }


def partition(pairs, month):
    start = np.datetime64(month, "M")
    step = np.timedelta64(1, "M")
    t0, t1, t2 = (stamp.astype("datetime64[h]").astype(int) for stamp in (start-step, start, start+step))
    target = pairs["target_hour"]
    return {"train": np.flatnonzero(target < t0 - HORIZON),
            "val": np.flatnonzero((target >= t0) & (target < t1 - HORIZON)),
            "test": np.flatnonzero((target >= t1) & (target < t2))}, [t0, t1, t2]


def radii(pairs, train, query, leave_one_out):
    """L1 physical terms plus exact circular distances; handle both definitions in chunks."""
    x = pairs["x"]
    ranges = np.ptp(x[train], axis=0)
    # Meteorology and electrical groups average three and two coordinates respectively.
    scaled = np.divide(x, ranges, out=np.zeros_like(x), where=ranges > 0) / [9, 9, 9, 6, 6]
    hour, year = calendar_phases(pairs["source_hour"])
    result = np.empty((2, len(query)))
    for start in range(0, len(query), 120):
        sub = query[start:start+120]
        physical = cdist(scaled[sub], scaled[train], metric="cityblock")
        if leave_one_out:
            physical[sub[:, None] == train] = np.inf
        h = np.abs(hour[sub, None] - hour[train])
        h = 2 * np.minimum(h, 1-h)
        y = np.abs(year[sub, None] - year[train])
        y = 2 * np.minimum(y, 1-y)
        for j, cal in enumerate((h, (h+y)/2)):
            distance = physical + cal/3
            distance.partition(K-1, axis=1)
            result[j, start:start+len(sub)] = distance[:, K-1]
    return result


def clock_regime(hours):
    hour = hours % 24
    return np.select([(hour >= 22) | (hour <= 4), (hour >= 10) & (hour <= 16)], [0, 2], 1)


def group_by_cuts(values, cuts):
    return np.searchsorted(cuts, values, side="left").astype(np.int8)


def build_design():
    check_inputs()
    DESIGN.mkdir(parents=True, exist_ok=True)
    description = create_pairs()
    pairs = load_arrays("pairs.npz")
    initial, _ = partition(pairs, MONTHS[0])
    initial_radiation = pairs["x"][initial["train"], 2]
    tertiles = np.quantile(initial_radiation[initial_radiation > RADIATION_FLOOR], [1/3, 2/3], method="linear")
    rad_cuts = np.r_[RADIATION_FLOOR, tertiles]
    assert (np.diff(rad_cuts) > 0).all()
    support = []
    windows = {}
    for month in MONTHS:
        indices, bounds = partition(pairs, month)
        train = indices["train"]
        tr = radii(pairs, train, train, True)
        cuts = np.quantile(tr, [.5, .9], axis=1, method="linear").T
        assert np.all(cuts[:, 1] > cuts[:, 0])
        fold = {**indices, "cuts": cuts[0], "seasonal_cuts": cuts[1], "radiation_cuts": rad_cuts,
                "source_sha256": SOURCE_SHA256}
        window = {}
        for split, idx in indices.items():
            d20 = tr if split == "train" else radii(pairs, train, idx, False)
            x_rad = pairs["x"][idx, 2]
            clock = clock_regime(pairs["source_hour"][idx]).astype(np.int8)
            labels = {"zone": group_by_cuts(d20[0], cuts[0]),
                      "seasonal_zone": group_by_cuts(d20[1], cuts[1]),
                      "radiation_regime": group_by_cuts(x_rad, rad_cuts), "clock_regime": clock}
            prefix = "" if split == "test" else split+"_"
            for key, array in {**labels, "d20": d20[0], "seasonal_d20": d20[1]}.items():
                fold[prefix+key] = array
            window[split] = {
                "n": len(idx), "source_first": str(iso_hour(pairs["source_hour"][idx[0]])),
                "source_last": str(iso_hour(pairs["source_hour"][idx[-1]])),
                "target_first": str(iso_hour(pairs["target_hour"][idx[0]])),
                "target_last": str(iso_hour(pairs["target_hour"][idx[-1]]))}
            for key, names in (("zone", ZONE_NAMES), ("seasonal_zone", ZONE_NAMES),
                               ("radiation_regime", RAD_NAMES), ("clock_regime", CLOCK_NAMES)):
                for i, name in enumerate(names):
                    subset = idx[labels[key] == i]
                    hours = pairs["source_hour"][subset]
                    radi = pairs["x"][subset, 2]
                    support.append({"window": month, "split": split, "definition": key, "stratum": name,
                                    "n": len(subset), "source_dates": len(np.unique(hours//24)),
                                    "min_radiation": float(radi.min()) if len(subset) else "",
                                    "max_radiation": float(radi.max()) if len(subset) else "",
                                    "zero_radiation": int(np.count_nonzero(radi == 0)),
                                    "clock_night": int(np.count_nonzero(clock_regime(hours) == 0))})
        window["purged_train_end_n"] = int(np.count_nonzero((pairs["target_hour"] >= bounds[0]-24) &
                                                           (pairs["target_hour"] < bounds[0])))
        window["purged_validation_end_n"] = int(np.count_nonzero((pairs["target_hour"] >= bounds[1]-24) &
                                                                (pairs["target_hour"] < bounds[1])))
        window["coverage_cuts"] = cuts[0].tolist()
        window["seasonal_coverage_cuts"] = cuts[1].tolist()
        windows[month] = window
        save_arrays(f"fold_{month}.npz", **fold)
    with (DESIGN / "support.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=support[0]); writer.writeheader(); writer.writerows(support)
    write_json(DESIGN / "design.json", {
        **description, "source_sha256": SOURCE_SHA256, "horizon_hours": HORIZON,
        "source_table": str(SOURCE.relative_to(BASE)), "target": "generation at exact UTC hour t+24",
        "entity": "One installation, Infecar. One row is a UTC hourly bucket.",
        "x_columns": X_COLUMNS, "lookback": 0, "issuance": "At close of the recorded origin hour.",
        "calendar_columns": CALENDAR_COLUMNS,
        "calendar_encoding": "2*pi times h/24 and (day_of_year-1+h/24)/(365 or 366) at origin, sine then cosine.",
        "network_input": "Five origin measurements plus four calendar coordinates. generation_t only for persistence.",
        "source_selection": "Complete five predictors at origin, observed generation at exactly t+24; no imputation.",
        "test_assignment": "Calendar month of target UTC. January 2025 ends at the last recorded target hour.",
        "purge": "Train targets < start of validation month minus 24h. Validation targets within previous month and < start of test month minus 24h. Test kept whole.",
        "coverage": "Exact d20 using only training examples. Equal group weights: two electrical features, three meteorological features, circular hour-of-day distance. Numerical absolute differences divided by training range; constant coordinate contributes zero. Group means. Unit circular arc scaled by two.",
        "seasonal_coverage": "Additional definition replaces clock group by average of normalized UTC-hour and annual arcs. All other terms fixed.",
        "strata": "Training leave-one-out d20 calibrates P50/P90 (linear): dense <=P50, intermediate <=P90, otherwise sparse. Both scales recalibrated per window.",
        "radiation": "Residual <=10 recorded units; above 10, tertiles of non-residual origins in the first training window; right-inclusive thresholds fixed for four months. Values refer to origin.",
        "radiation_cuts": rad_cuts.tolist(), "radiation_tertile_calibration_n": int(np.count_nonzero(initial_radiation > 10)),
        "utc_clock": "22:00..04:00 night-clock, 10:00..16:00 day-clock, other origin hours shoulder. These are clock bands.",
        "windows": windows})


def reconstruct_from_source():
    """Independent stream parser, exact datetime join, and calendar from the Python standard library."""
    rows = []
    by_time = {}
    with SOURCE.open(newline="") as src:
        for row_num, row in enumerate(csv.DictReader(src, delimiter="\t")):
            stamp = datetime.strptime(row["instant"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            assert stamp.minute == stamp.second == 0 and stamp not in by_time
            by_time[stamp] = row_num
            values = [float(row[name]) if row[name] else np.nan for name in X_COLUMNS]
            rows.append((stamp, values, float(row["generation"])))
    records = []
    for row_num, (stamp, x, generation) in enumerate(rows):
        target = stamp + timedelta(hours=24)
        if not np.isfinite(x).all() or target not in by_time:
            continue
        future_row = by_time[target]
        year_start = datetime(stamp.year, 1, 1, tzinfo=timezone.utc)
        h_angle = np.pi * stamp.hour / 12
        y_angle = 2*np.pi*(stamp-year_start).total_seconds() / (86400*(365+gregorian.isleap(stamp.year)))
        records.append((stamp, target, row_num, future_row, x, generation, rows[future_row][2],
                        [np.sin(h_angle), np.cos(h_angle), np.sin(y_angle), np.cos(y_angle)]))
    return records


def audit_radii(x, source_hour, idx, train, loo):
    """Independent check of the two metrics using unscaled differences and explicit group means."""
    low = x[train].min(axis=0)
    scale = x[train].max(axis=0) - low
    hour = source_hour % 24
    times = [datetime.fromtimestamp(int(t)*3600, tz=timezone.utc) for t in source_hour]
    year = np.array([(t.timetuple().tm_yday-1+t.hour/24)/(365+gregorian.isleap(t.year)) for t in times])
    out = np.empty((2, len(idx)))
    for start in range(0, len(idx), 80):
        ix = idx[start:start+80]
        delta = np.abs(x[ix, None, :] - x[train][None, :, :])
        delta = np.divide(delta, scale, out=np.zeros_like(delta), where=scale > 0)
        physical = (delta[:, :, :3].mean(axis=2) + delta[:, :, 3:].mean(axis=2))/3
        if loo:
            physical[ix[:, None] == train] = np.inf
        h = np.abs(hour[ix, None] - hour[train])
        dh = np.minimum(h, 24-h)/12
        d = np.abs(year[ix, None] - year[train])
        dy = 2*np.minimum(d, 1-d)
        for j, calendar_distance in enumerate((dh, (dh+dy)/2)):
            distances = physical+calendar_distance/3
            out[j, start:start+len(ix)] = np.partition(distances, 19, axis=1)[:, 19]
    return out


def audit_design():
    check_inputs()
    pairs = load_arrays("pairs.npz")
    records = reconstruct_from_source()
    t, future, source_row, target_row, x, generation, y, cal = zip(*records)
    base_flags = {
        "x": np.array_equal(x, pairs["x"]), "y": np.array_equal(y, pairs["y"]),
        "generation_t": np.array_equal(generation, pairs["generation_t"]),
        "source_row": np.array_equal(source_row, pairs["source_row"]),
        "target_row": np.array_equal(target_row, pairs["target_row"]),
        "source_hour": np.array_equal([int(s.timestamp())//3600 for s in t], pairs["source_hour"]),
        "target_hour": np.array_equal([int(s.timestamp())//3600 for s in future], pairs["target_hour"]),
        "id": np.array_equal([s.strftime("energigran:%Y-%m-%dT%H:00Z") for s in t], pairs["example_id"]),
        "unique_ids": len(set(pairs["example_id"])) == len(records),
        "exact_horizon": np.all(pairs["target_hour"]-pairs["source_hour"] == HORIZON),
        "calendar": np.allclose(cal, pairs["calendar"], atol=2e-15, rtol=0),
        "x_columns": pairs["x_columns"].tolist() == X_COLUMNS,
        "calendar_columns": pairs["calendar_columns"].tolist() == CALENDAR_COLUMNS,
        "source_digest": str(pairs["source_sha256"]) == SOURCE_SHA256,
    }
    assert all(base_flags.values()), {key: value for key, value in base_flags.items() if not value}
    windows = {}
    all_tests = set()
    last_tr = set()
    rad_cuts = None
    for month in MONTHS:
        fold = load_arrays(f"fold_{month}.npz")
        origin = datetime.strptime(month, "%Y-%m").replace(tzinfo=timezone.utc)
        val = (origin - timedelta(days=1)).replace(day=1)
        stop = (origin + timedelta(days=32)).replace(day=1)
        lag = timedelta(hours=24)
        expected = {
            "train": [i for i, f in enumerate(future) if f < val-lag],
            "val": [i for i, f in enumerate(future) if val <= f < origin-lag],
            "test": [i for i, f in enumerate(future) if origin <= f < stop],
        }
        for name, ids in expected.items():
            assert np.array_equal(ids, fold[name])
        a, b, c = [fold[k] for k in ("train", "val", "test")]
        assert future[a[-1]] < t[b[0]] and future[b[-1]] < t[c[0]]
        assert last_tr.issubset(set(a))
        last_tr = set(a)
        assert all_tests.isdisjoint(c)
        all_tests.update(c)
        if rad_cuts is None:
            rad = np.sort(np.array([x[i][2] for i in a if x[i][2] > RADIATION_FLOOR]))
            rad_cuts = [10., *np.interp(np.array([1/3, 2/3])*(len(rad)-1), np.arange(len(rad)), rad)]
        np.testing.assert_allclose(fold["radiation_cuts"], rad_cuts, atol=1e-10, rtol=0)
        max_abs_radius_error = 0.
        near_boundary = 0
        for split in ("train", "val", "test"):
            idx = fold[split]
            pre = "" if split == "test" else split+"_"
            r = audit_radii(pairs["x"], pairs["source_hour"], idx, a, split == "train")
            for j, definition in enumerate(("", "seasonal_")):
                stored = fold[pre+definition+"d20"]
                max_abs_radius_error = max(max_abs_radius_error, float(np.max(np.abs(r[j]-stored))))
                np.testing.assert_allclose(r[j], stored, atol=2e-14, rtol=0)
                if split == "train":
                    cuts = np.quantile(r[j], [.5, .9], method="linear")
                    np.testing.assert_allclose(cuts, fold[definition+"cuts"], atol=2e-14, rtol=0)
                thresholds = fold[definition+"cuts"]
                groups = (stored > thresholds[0]).astype(int) + (stored > thresholds[1])
                assert np.array_equal(groups, fold[pre+definition+"zone"])
                direct = (r[j] > thresholds[0]).astype(int) + (r[j] > thresholds[1])
                borderline = (np.abs(r[j][:, None]-thresholds) < 2e-14).any(axis=1)
                assert np.array_equal(direct[~borderline], groups[~borderline])
                near_boundary += int(np.count_nonzero(borderline))
            group_rad = [sum(x[i][2] > cut for cut in rad_cuts) for i in idx]
            assert np.array_equal(group_rad, fold[pre+"radiation_regime"])
            group_clock = [0 if t[i].hour in (22, 23, 0, 1, 2, 3, 4) else
                           2 if 10 <= t[i].hour <= 16 else 1 for i in idx]
            assert np.array_equal(group_clock, fold[pre+"clock_regime"])
        windows[month] = {
            **{s: len(fold[s]) for s in expected}, "strict_purges": True,
            "radiation_and_clock_labels_verified_all_splits": True,
            "radii_and_percentiles_verified_all_splits": True, "max_abs_d20_error": max_abs_radius_error,
            "distances_within_roundoff_of_a_cut": near_boundary,
            "test_zone": np.bincount(fold["zone"], minlength=3).tolist(),
            "test_seasonal_zone": np.bincount(fold["seasonal_zone"], minlength=3).tolist(),
            "test_radiation": np.bincount(fold["radiation_regime"], minlength=4).tolist(),
            "fold_sha256": sha(DESIGN / f"fold_{month}.npz")}
    write_json(DESIGN / "audit.json", {
        "status": "passed", "source_sha256": sha(SOURCE), "pairs_sha256": sha(DESIGN / "pairs.npz"),
        "module_sha256": sha(__file__), "ndistinct_test_hours": len(all_tests), "pairs": len(records),
        "reconstruction_checks": {k: bool(v) for k, v in base_flags.items()},
        "checks": "Reconstructed joins, calendar and exact purged month membership from TSV with datetime. Independently recomputed every d20 for train/validation/test, both geometries, and classifications. Distances on cut boundaries are verified against stored exact inequalities.",
        "windows": windows})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("design", "audit", "all"), nargs="?", default="all")
    stage = parser.parse_args().stage
    if stage in ("design", "all"):
        build_design()
    if stage in ("audit", "all"):
        audit_design()
