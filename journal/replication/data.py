"""Build common chronological cohorts using the archived design and raw histories."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parent
PAPER = ROOT.parents[1]
RUNS = Path(os.environ.get("PICOTA_REPLICATION_RUN", ROOT / "runs")).resolve()
SOURCE_ROOT = Path(os.environ.get("PICOTA_REPLICATION_SOURCE", PAPER)).resolve()
WINDOWS = {"europlatano": ("2022", "2023", "2024", "2025"),
           "energigran": ("2024-10", "2024-11", "2024-12", "2025-01")}
if case := os.environ.get("PICOTA_REPLICATION_CASE"):
    WINDOWS = {case: WINDOWS[case]}
CAPACITY_INPUT = 168
AGRO_HISTORY = ("mediana28", "mediana84", "n28", "n84", "dias_desde_entrega")
INF_HISTORY = tuple(f"generation_lag{lag}" for lag in (1, 3, 24, 48, 168))
WEATHER = ("Infecar.radiation", "Infecar.temperature")
WX_HISTORY = tuple(f"{field}_lag{lag}" for field in WEATHER for lag in (24, 48, 168))
WX_FORECAST = tuple(f"{field}_forecast" for field in WEATHER)


def digest(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    staging = path.with_suffix(path.suffix + ".partial")
    staging.write_text(json.dumps(payload, indent=2, ensure_ascii=False, allow_nan=False) + "\n")
    staging.replace(path)


def save(path, **arrays):
    path.parent.mkdir(parents=True, exist_ok=True)
    staging = path.with_suffix(".partial.npz")
    np.savez_compressed(staging, **arrays)
    staging.replace(path)


def load(path):
    with np.load(path, allow_pickle=False) as z:
        return {k: z[k] for k in z.files}


def day(value):
    return np.datetime64(value, "D").astype(int)


def calendar(hours):
    stamps = pd.to_datetime(hours, unit="h", utc=True)
    daily = (hours % 24) / 24
    annual = (stamps.dayofyear.to_numpy() - 1 + daily) / np.where(stamps.is_leap_year, 366, 365)
    return np.column_stack([f(2 * np.pi * a) for a in (daily, annual) for f in (np.sin, np.cos)])


def daylight(closing_hours):
    # NOAA fractional-year equations; classify by midpoint of the target hour.
    stamps = pd.to_datetime(closing_hours, unit="h", utc=True) - pd.Timedelta(minutes=30)
    hour = stamps.hour.to_numpy() + stamps.minute.to_numpy() / 60
    year = 2 * np.pi * (stamps.dayofyear.to_numpy() - 1 + (hour - 12) / 24) / np.where(stamps.is_leap_year, 366, 365)
    eq = 229.18 * (.000075 + .001868*np.cos(year) - .032077*np.sin(year)
                   - .014615*np.cos(2*year) - .040849*np.sin(2*year))
    dec = (.006918 - .399912*np.cos(year) + .070257*np.sin(year)
           - .006758*np.cos(2*year) + .000907*np.sin(2*year)
           - .002697*np.cos(3*year) + .00148*np.sin(3*year))
    lat, lon = np.radians(28.106), -15.446
    angle = np.radians((hour*60 + eq + 4*lon)/4 - 180)
    return np.sin(lat)*np.sin(dec) + np.cos(lat)*np.cos(dec)*np.cos(angle) > 0


def hourly_lag(series, hours, lag):
    return series.reindex(np.asarray(hours) - lag).to_numpy(float)


def impute(train, values):
    """Use training medians and report an explicit mask for every nullable field."""
    finite = np.isfinite(train)
    medians = np.array([np.median(column[valid]) if valid.any() else 0.
                        for column, valid in zip(train.T, finite.T)])
    present = np.isfinite(values)
    return np.where(present, values, medians), ~present


def weather_origin_forecasts(raw):
    hours = raw.index.to_numpy()
    month = pd.to_datetime(hours, unit="h").to_numpy().astype("datetime64[M]")
    prediction = np.empty((len(hours), len(WEATHER)))
    fallback = np.zeros_like(prediction, dtype=bool)
    latest_label = np.full_like(prediction, np.iinfo(np.int64).min, dtype=np.int64)
    for col, field in enumerate(WEATHER):
        observations = raw[field]
        current = observations.to_numpy(float)
        x = np.column_stack([hourly_lag(observations, hours, lag) for lag in (0, 24, 48, 168)] + [calendar(hours+24)])
        target = hourly_lag(observations, hours, -24)
        for start in np.unique(month):
            cut = start.astype("datetime64[h]").astype(int)
            rows = month == start
            train = (hours + 24 < cut) & np.isfinite(target) & np.isfinite(current)
            if train.sum() < CAPACITY_INPUT:
                prediction[rows, col] = current[rows]
                fallback[rows, col] = True
                continue
            filled, missing = impute(x[train], x)
            design = np.column_stack((filled, missing[:, :4]))
            scale = StandardScaler().fit(design[train])
            fit = Ridge(alpha=1.).fit(scale.transform(design[train]), target[train])
            forecast = fit.predict(scale.transform(design[rows]))
            prediction[rows, col] = np.maximum(forecast, 0) if col == 0 else forecast
            latest_label[rows, col] = int(np.max(hours[train]+24))
    return prediction, fallback, latest_label


def profile_history(table, origins, profiles):
    result = np.full((len(origins), 5), np.nan)
    result[:, 2:4] = 0
    points = pd.DataFrame({"day": origins, "profile": profiles})
    for key, rows in points.groupby("profile", sort=False).indices.items():
        series = table.loc[key]
        days = series.index.to_numpy(int)
        production = series.to_numpy(float)
        times = origins[rows]
        ends = np.searchsorted(days, times, side="left")
        for column, horizon in enumerate((28, 84)):
            starts = np.searchsorted(days, times-horizon, side="left")
            result[rows, column+2] = ends-starts
            for position, low, high in zip(rows, starts, ends):
                if low < high:
                    result[position, column] = np.median(production[low:high])
        observed = ends > 0
        result[rows[observed], 4] = times[observed]-days[ends[observed]-1]
    return result


def capped_agro_train(data, eligible):
    # Match data.capped_train in the original design for the reserve.
    date = data["day"][eligible].astype("datetime64[D]").astype("datetime64[M]").astype(int)
    strata = pd.DataFrame({"quarter": date//3, "island": data["island"][eligible], "category": data["category"][eligible]})
    labels = strata.groupby(["quarter", "island", "category"], sort=True).ngroup().to_numpy()
    counts = np.bincount(labels)
    quota, remainder = np.divmod(20000*counts, len(eligible))
    order = np.argsort(-remainder, kind="stable")
    quota[order[:20000-int(quota.sum())]] += 1
    order = np.lexsort((data["example_id"][eligible], labels))
    relative_rank = np.arange(len(eligible)) - np.repeat(np.r_[0, counts.cumsum()[:-1]], counts)
    return np.sort(eligible[order[relative_rank < np.repeat(quota, counts)]])


def design(case, reserve=False):
    case_root = SOURCE_ROOT / case
    inputs = case_root / "inputs" / case / "data" / f"{case}.tsv"
    original = case_root / "results" / "design"
    pairs_path = original / "pairs.npz"
    paired = load(pairs_path)
    source_sha = digest(inputs)
    if source_sha != str(paired["source_sha256"]):
        raise ValueError(f"Original source changed: {inputs}")
    raw = pd.read_csv(inputs, sep="\t", float_precision="round_trip",
                      dtype={"Category": str, "Island": str} if case == "europlatano" else None)
    if case == "europlatano":
        origin, target = paired["day"], paired["target_day"]
        weather_measurement = np.empty((len(origin), 0))
        fields = ["Category", "Island", "Area", "Altitude"]
        raw["day"] = pd.to_datetime(raw.instant, utc=True).to_numpy(dtype="datetime64[D]").astype(int)
        raw["profile"] = raw.groupby(fields, sort=True).ngroup()
        counts = raw.groupby(["profile", "day"], sort=True).Production.mean()
        weather = {}
        current = paired["production_t"]
        history = profile_history(counts, origin, paired["profile"])
        day_flag = np.ones(len(origin), dtype=bool)
        names = [*paired["columns"], "weekday", "month"]
        cal = np.column_stack((((origin+3) % 7) / 6,
                    (origin.astype("datetime64[D]").astype("datetime64[M]").astype(int) % 12) / 11))
    else:
        origin, target = paired["source_hour"], paired["target_hour"]
        raw.index = pd.to_datetime(raw.instant, utc=True).to_numpy(dtype="datetime64[h]").astype(int)
        if not raw.index.is_unique or not raw.index.is_monotonic_increasing:
            raise ValueError("Infecar hours must be unique and ordered")
        current = paired["generation_t"]
        history = np.column_stack([hourly_lag(raw.generation, origin, lag) for lag in (1, 3, 24, 48, 168)])
        forecast, fallback, latest = weather_origin_forecasts(raw)
        pos = raw.index.get_indexer(origin)
        if (pos < 0).any():
            raise ValueError("Missing origin hour")
        if not np.isfinite(forecast[pos]).all() or not (latest[pos] < origin[:, None]).all():
            raise ValueError("Non-finite or non-chronological weather forecasts")
        weather = {"wx_history": np.column_stack([hourly_lag(raw[field], origin, lag)
                    for field in WEATHER for lag in (24, 48, 168)]),
                   "wx_forecast": forecast[pos], "wx_fallback": fallback[pos], "wx_latest_label": latest[pos]}
        weather_measurement = np.column_stack([hourly_lag(raw[field], origin, -24) for field in WEATHER])
        day_flag = daylight(target)
        names = [*paired["x_columns"], *paired["calendar_columns"]]
        cal = paired["calendar"]
    fixed = np.column_stack((paired["x"], cal))
    windows = ("2026",) if reserve else WINDOWS[case]
    for window in windows:
        old = original / f"fold_{window}.npz"
        if reserve:
            start_valid, start_test = day("2025-01-01"), day("2026-01-01")
            test = np.flatnonzero(target >= start_test)
            pool = np.flatnonzero(target < start_valid-28)
            train = capped_agro_train(paired, pool)
            val = np.flatnonzero((target >= start_valid) & (target < origin[test].min()))
        else:
            prior = load(old)
            train, val, test = (prior[k] for k in ("train", "val", "test"))
        if not (target[train].max() < origin[val].min() and target[val].max() < origin[test].min()):
            raise ValueError("Target dates cross a forecast origin at the split")
        indices = np.concatenate((train, val, test))
        if len(np.unique(indices)) != len(indices) or not np.all((target-origin)[indices] == (28 if case == "europlatano" else 24)):
            raise ValueError("Invalid identifiers or horizon")
        values = fixed[indices]
        feature_names = list(names)
        if case == "europlatano":
            for key in ("category", "island"):
                categories = np.unique(paired[key][train])
                values = np.column_stack((values, paired[key][indices, None] == categories))
                feature_names += [f"{key}:{entry}" for entry in categories]
        path = RUNS / "data" / case / f"{window}.npz"
        arrays = dict(x=values, columns=np.asarray(feature_names), y=paired["y"][indices], current=current[indices],
                      origin=origin[indices], target=target[indices], example_id=paired["example_id"][indices],
                      splits=np.asarray([len(train), len(val), len(test)]), history=history[indices],
                      daytime=day_flag[indices], weather_observed_target=weather_measurement[indices],
                      **{k: v[indices] for k, v in weather.items()})
        if path.exists():
            previous = load(path)
            if previous.keys() != arrays.keys():
                raise ValueError(f"Unexpected fields in frozen design: {path}")
            for name, value in arrays.items():
                np.testing.assert_array_equal(previous[name], value, err_msg=f"{path}: {name}")
        else:
            save(path, **arrays)
        write_json(path.with_suffix(".json"), {"sha256": digest(path), "source_sha256": source_sha,
                   "original_pair_sha256": digest(pairs_path), "original_fold_sha256": None if reserve else digest(old),
                   "rows": dict(zip(("train", "validation", "test"), map(len, (train, val, test)))),
                   "max_train_target": int(target[train].max()), "max_val_target": int(target[val].max()),
                   "min_val_origin": int(origin[val].min()), "min_test_origin": int(origin[test].min()),
                   "history_missing": np.sum(~np.isfinite(history[indices]), axis=0).tolist()})
        print(case, window, len(train), len(val), len(test), flush=True)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--reserve", action="store_true")
    args = parser.parse_args()
    if args.reserve:
        if not (RUNS / "selection.json").exists():
            raise RuntimeError("Freeze candidate selection before opening the reserve")
        design("europlatano", reserve=True)
    else:
        for case in WINDOWS:
            design(case)
