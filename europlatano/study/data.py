"""Europlátano profile-day observations and purged chronological study windows."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd


PAPER = Path(__file__).resolve().parents[1]
DESIGN = PAPER / "results" / "design"
SOURCE = PAPER / "inputs" / "europlatano" / "data" / "europlatano.tsv"
NUMERIC = [
    "Area", "Territory.Temperature:Average", "Territory.Temperature:Min",
    "Territory.Temperature:Max", "Territory.Precipitation", "Territory.Humidity",
    "Territory.WindSpeed:Average", "Territory.WindDirection",
    "Territory.WindSpeed:Max", "Altitude",
]
PROFILE_KEY = ["Category", "Island", "Area", "Altitude"]
HORIZON = 28
YEARS = (2022, 2023, 2024, 2025)


def sha(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verify_input_manifest():
    directory = SOURCE.parents[1]
    files = {}
    for line in (directory/"checksums.sha256").read_text().splitlines():
        expected, name = line.split(maxsplit=1)
        if sha(directory/name) != expected:
            raise ValueError(f"Input checksum mismatch for {name}")
        files[name] = expected
    if "data/europlatano.tsv" not in files:
        raise ValueError("The source table is missing from the bundled manifest")
    return files


def day_number(value):
    return np.datetime64(value, "D").astype(int)


def iso(days):
    return np.asarray(days).astype("datetime64[D]").astype(str)


def archive(path, **arrays):
    """Atomically publish the compressed archive for concurrent study stages."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".partial.npz")
    np.savez_compressed(temporary, **arrays)
    temporary.replace(path)


def load_pairs():
    with np.load(DESIGN / "pairs.npz", allow_pickle=False) as archive_data:
        return {key: archive_data[key] for key in archive_data}


def create_pairs():
    verify_input_manifest()
    source = pd.read_csv(SOURCE, sep="\t", float_precision="round_trip",
                         dtype={"Category": str, "Island": str})
    source["day"] = pd.to_datetime(source["instant"], utc=True).dt.tz_localize(None).to_numpy(
        dtype="datetime64[D]").astype("int64")
    if not np.isfinite(source[NUMERIC + ["Production"]]).all().all():
        raise ValueError("The published snapshot contains invalid numerical values")
    if source[PROFILE_KEY].isna().any().any():
        raise ValueError("An incomplete profile key was found")
    # The analysis unit is a profile-day, averaging repeated records of that unit.
    source["profile"] = source.groupby(PROFILE_KEY, sort=True).ngroup()
    buckets = source.groupby(["day", "profile"], as_index=False, sort=True).agg({
        **{key: "mean" for key in NUMERIC + ["Production"]}, "Category": "first", "Island": "first"})
    future = buckets[["profile", "day", "Production"]].rename(columns={"Production": "y"})
    future["day"] -= HORIZON
    joined = buckets.merge(future, on=["day", "profile"], how="inner", validate="one_to_one",
                           sort=False).sort_values(["day", "profile"], kind="stable")
    day = joined.day.to_numpy(dtype="int64")
    category = joined.Category.to_numpy(dtype=str)
    island = joined.Island.to_numpy(dtype=str)
    x = joined[NUMERIC].to_numpy(dtype="float64")
    profile = joined.profile.to_numpy(dtype="int64")
    # Content-based identifiers are derived directly from the observed profile and dates.
    stamps = {item: value + "T00:00:00Z" for item, value in zip(np.unique(np.r_[day, day+HORIZON]),
                         iso(np.unique(np.r_[day, day+HORIZON])))}
    ids = []
    for i, origin in enumerate(day):
        payload = ["europlatano", [category[i], island[i], x[i, 0], x[i, -1]],
                   stamps[origin], stamps[origin + HORIZON]]
        ids.append(hashlib.sha256(json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest())
    if len(set(ids)) != len(joined):
        raise ValueError("Duplicate profile-day identifiers")
    archive(DESIGN / "pairs.npz", x=x, day=day, target_day=day+HORIZON,
            y=joined.y.to_numpy(dtype="float64"), production_t=joined.Production.to_numpy(dtype="float64"),
            profile=profile, category=category, island=island, example_id=np.array(ids, dtype="U64"),
            columns=np.array(NUMERIC), source_sha256=sha(SOURCE))
    metadata = {"source": str(SOURCE.relative_to(PAPER)), "source_sha256": sha(SOURCE),
                "rows": len(source), "profile_days": len(buckets), "matched_pairs": len(joined),
                "missing_future_observation": len(buckets)-len(joined), "profiles": int(len(set(profile))),
                "first_target": iso(day.min()+HORIZON).item(), "last_target": iso(day.max()+HORIZON).item(),
                "id_scheme": "SHA256 of the case name, four profile attributes, origin and target timestamps; generated from the bundled TSV."}
    (DESIGN / "cohort.json").write_text(json.dumps(metadata, indent=2, ensure_ascii=False) + "\n")
    print(json.dumps(metadata), flush=True)


def annual_split(pairs, year):
    # Hold out complete target years. A training label must be known strictly before
    # the first possible origin in validation; apply the same rule before testing.
    target = pairs["target_day"]
    start_val = day_number(f"{year-1}-01-01")
    start_test = day_number(f"{year}-01-01")
    end_test = day_number(f"{year+1}-01-01")
    train = np.flatnonzero(target < start_val-HORIZON)
    val = np.flatnonzero((target >= start_val) & (target < start_test-HORIZON))
    test = np.flatnonzero((target >= start_test) & (target < end_test))
    assert target[train].max() < pairs["day"][val].min()
    assert target[val].max() < pairs["day"][test].min()
    return train, val, test


def capped_train(pairs, pool, limit=20_000):
    if len(pool) <= limit:
        return pool
    months = pairs["day"][pool].astype("datetime64[D]").astype("datetime64[M]").astype("int64")
    strata = pd.DataFrame({"quarter": months//3, "island": pairs["island"][pool],
                           "category": pairs["category"][pool]})
    strata["stratum"] = strata.groupby(["quarter", "island", "category"], sort=True).ngroup()
    labels = strata.stratum.to_numpy()
    counts = np.bincount(labels)
    quota, remainder = np.divmod(limit*counts, len(pool))
    order = np.argsort(-remainder, kind="stable")
    quota[order[:limit-int(quota.sum())]] += 1
    order = np.lexsort((pairs["example_id"][pool], labels))
    relative_rank = np.arange(len(pool)) - np.repeat(np.r_[0, counts.cumsum()[:-1]], counts)
    selected = pool[order[relative_rank < np.repeat(quota, counts)]]
    assert len(np.unique(selected)) == limit
    return np.sort(selected)


def save_indices(pairs):
    for year in YEARS:
        pool, val, test = annual_split(pairs, year)
        train = capped_train(pairs, pool)
        archive(DESIGN / f"indices_{year}.npz", pool=pool, train=train, val=val, test=test)


def audit_source(pairs):
    """Stream the TSV independently of the pandas grouping and join used for construction."""
    n = len(pairs["y"])
    targets = np.zeros(n)
    current = np.zeros(n)
    features = np.zeros((n,len(NUMERIC)))
    origin_counts = np.zeros(n,dtype=int)
    target_counts = np.zeros(n,dtype=int)
    origin = {}
    for i in range(n):
        entity = (str(pairs["category"][i]),str(pairs["island"][i]),
                  float(pairs["x"][i,0]),float(pairs["x"][i,-1]))
        origin[entity, int(pairs["day"][i])] = i
    if len(origin)!=n:
        raise ValueError("Repeated profile-day key in the cohort")
    observed = defaultdict(set)
    days = {}
    epoch = date(1970,1,1).toordinal()
    rows = 0
    with SOURCE.open(newline="") as stream:
        for row in csv.DictReader(stream,delimiter="\t"):
            rows += 1
            entity = (row["Category"],row["Island"],float(row["Area"]),float(row["Altitude"]))
            stamp = row["instant"][:10]
            if stamp not in days:
                days[stamp] = date.fromisoformat(stamp).toordinal() - epoch
            day = days[stamp]
            observed[entity].add(day)
            position = origin.get((entity,day))
            if position is not None:
                features[position] += [float(row[column]) for column in NUMERIC]
                current[position] += float(row["Production"])
                origin_counts[position] += 1
            position = origin.get((entity,day-HORIZON))
            if position is not None:
                targets[position] += float(row["Production"])
                target_counts[position] += 1
    expected = 0
    for entity, present in observed.items():
        for day in present:
            if day+HORIZON not in present:
                continue
            expected += 1
            i = origin[entity,day]
            stamps = [(date.fromordinal(epoch+d).isoformat()+"T00:00:00Z") for d in (day,day+HORIZON)]
            encoded = json.dumps(["europlatano",entity,*stamps],ensure_ascii=False,separators=(",",":")).encode()
            assert pairs["example_id"][i] == hashlib.sha256(encoded).hexdigest()
    assert expected == n and np.all(origin_counts>0) and np.all(target_counts>0)
    features /= origin_counts[:,None]
    current /= origin_counts
    targets /= target_counts
    maximum = {}
    for name, computed in (("x",features),("production_t",current),("y",targets)):
        np.testing.assert_allclose(pairs[name], computed, rtol=0, atol=1e-12)
        maximum[name] = float(np.max(np.abs(pairs[name]-computed)))
    np.testing.assert_array_equal(pairs["target_day"]-pairs["day"], np.full(n,HORIZON))
    return {"raw_rows_streamed":rows,"profile_days_reconstructed":sum(map(len,observed.values())),
            "exact_horizon_pairs_reconstructed":n, "independently_recomputed_ids":expected,
            "max_absolute_difference":maximum}


def audit_strata(pairs,pool,train):
    months = pairs["day"].astype("datetime64[D]").astype("datetime64[M]").astype("int64")
    def key(i):
        return int(months[i])//3, str(pairs["island"][i]), str(pairs["category"][i])
    groups = defaultdict(list)
    for i in pool:
        groups[key(i)].append(i)
    used = Counter(key(i) for i in train)
    quotas,remainders = {},{}
    for k,items in groups.items():
        quotas[k],remainders[k] = divmod(len(train)*len(items),len(pool))
    extra = len(train)-sum(quotas.values())
    for k in sorted(groups,key=lambda x:(-remainders[x],x))[:extra]:
        quotas[k] += 1
    assert all(used[k]==quotas[k] for k in groups)
    selected = {i for k,items in groups.items()
                for i in sorted(items,key=lambda j:pairs["example_id"][j])[:quotas[k]]}
    assert selected == set(train)
    return len(groups)


def audit_design(pairs):
    """Verify source rows, proportional sampling, temporal boundaries and exact distances."""
    from study.coverage import Space, subset
    manifest = verify_input_manifest()
    source = audit_source(pairs)
    checks = {}
    all_test = []
    for year in YEARS:
        with np.load(DESIGN / f"fold_{year}.npz") as fold:
            train, val, test = (fold[name] for name in ("train","val","test"))
            with np.load(DESIGN / f"indices_{year}.npz") as stored:
                pool = stored["pool"]
                for key in ("train","val","test"):
                    np.testing.assert_array_equal(fold[key],stored[key])
            expected = (pairs["target_day"]>=day_number(f"{year}-01-01")) & (
                        pairs["target_day"]<day_number(f"{year+1}-01-01"))
            np.testing.assert_array_equal(test,np.flatnonzero(expected))
            strata = audit_strata(pairs,pool,train)
            assert len(set(np.r_[train, val, test])) == len(train)+len(val)+len(test)
            assert pairs["target_day"][train].max() < pairs["day"][val].min()
            assert pairs["target_day"][val].max() < pairs["day"][test].min()
            dropped = np.setdiff1d(train, fold["train_e3"])
            assert set(dropped) <= set(train[fold["train_zone"] == "sparse"])
            assert len(dropped) == int(.75*(fold["train_zone"] == "sparse").sum())
            assert len(fold["train_e3_random"]) == len(fold["train_e3"])
            assert np.isin(fold["train_e3_random"],train).all()
            training = subset(pairs,train)
            space = Space(training)
            queries = np.linspace(0,len(test)-1,33).astype(int)
            tests = subset(pairs,test[queries])
            own = np.linspace(0,len(train)-1,31).astype(int)
            train_sample = subset(training,own)
            self_result = space.distances(train_sample, own=own)
            for group,query_set,index,result in (("training",train_sample,own,self_result),
                                                ("test",tests,queries,fold)):
                query_coordinates = space.coordinates(query_set)
                for i,pos in enumerate(index):
                    # Exhaustively evaluate each row distance. The tree's grouped
                    # retrieval and seasonal-copy logic are bypassed here.
                    difference = abs(query_coordinates[i] - space.xyz)
                    arc = difference[:, -1]
                    distance = difference[:,:-1].sum(axis=1) + np.minimum(arc, space.period-arc)
                    distance += (training["island"] != query_set["island"][i])/12
                    distance += (training["category"] != query_set["category"][i])/12
                    if group == "training":
                        distance[pos] = np.inf
                    expected = np.sort(distance)
                    lookup_index = i if group == "training" else pos
                    for k in (10,20,40):
                        np.testing.assert_allclose(expected[k-1], result[f"d{k}"][lookup_index], atol=1e-13)
                    if group == "training":
                        distance[training["day"]==query_set["day"][i]] = np.inf
                    order = np.argsort(distance)
                    _, first = np.unique(training["day"][order],return_index=True)
                    distinct_dates = distance[order[np.sort(first)[19]]]
                    np.testing.assert_allclose(distinct_dates, result["d20_dates"][lookup_index], atol=1e-13)
            all_test.extend(test.tolist())
            checks[year] = {"test_examples_bruteforce":len(queries), "training_examples_bruteforce":len(own),
                            "proportional_stratum_quotas_and_within_stratum_selection_verified":strata,
                            "all_four_distance_definitions_match": True, "purges": True,
                            "equal_thinning_budget": True, "thinning_targets_only_prespecified_sparse_rows": True}
    assert len(all_test) == len(set(all_test))
    audit = {"outcome":"passed","source_sha256":sha(SOURCE),"verified_input_files":len(manifest),
             "source_reconstruction":source,
             "complete_horizon_pairs":len(pairs["day"]), "unique_temporal_evaluation_rows":len(all_test),
             "windows":checks}
    (DESIGN / "audit.json").write_text(json.dumps(audit,indent=2)+"\n")
    print(json.dumps(audit),flush=True)


def audit_portability():
    """Rebuild and audit a clean, relocatable copy consisting only of the inputs and two modules."""
    import os
    import shutil
    import subprocess
    import sys
    import tempfile
    scripts = ("study/data.py","study/coverage.py")
    commands = [("study.data","all"),("study.data","audit")]
    environment = {key:value for key,value in os.environ.items() if key not in ("PYTHONPATH","PYTHONHOME")}
    environment.update(OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1")
    matched = {}
    with tempfile.TemporaryDirectory(prefix="europlatano-design-") as directory:
        isolated = Path(directory)
        shutil.copytree(PAPER/"inputs/europlatano",isolated/"inputs/europlatano")
        (isolated/"study").mkdir()
        for script in scripts:
            shutil.copyfile(PAPER/script,isolated/script)
        for module,stage in commands:
            subprocess.run([sys.executable,"-m",module,stage],cwd=isolated,env=environment,check=True)
        rebuilt = isolated/"results/design"
        for year in YEARS:
            name = f"fold_{year}.npz"
            with np.load(DESIGN/name) as original,np.load(rebuilt/name) as other:
                assert set(other.files) == set(original.files)
                names = {}
                for key in sorted(original.files):
                    a,b = original[key],other[key]
                    assert a.dtype == b.dtype and a.shape == b.shape
                    np.testing.assert_array_equal(a,b)
                    names[key] = hashlib.sha256(a.tobytes(order="C")).hexdigest()
                matched[year] = names
        isolated_audit = json.loads((rebuilt/"audit.json").read_text())
        assert isolated_audit == json.loads((DESIGN/"audit.json").read_text())
    report = {"outcome":"passed","python_path_removed":True,
              "initial_contents":["inputs/europlatano",*scripts],"included_result_files_at_start":0,
              "commands":[f"python3 -m {module} {stage}" for module,stage in commands],
              "script_sha256":{name:sha(PAPER/name) for name in scripts},
              "all_fold_keys_types_shapes_and_values_match":True,"fold_arrays_sha256":matched,
              "independent_source_audit_matches":True,"local_source_sha256":sha(SOURCE),
              "runtime_scope":"Rebuilt with the installed Python and numerical packages on the same machine.",
              "provenance_notes":["The bundled table and eight supporting files match the received bytes. The source table agrees with its original inventory.",
                  "The received metadata.json differs from the digest in the original inventory; both digests appear in inputs/europlatano/README.md.",
                  "The upstream CC BY-NC 4.0 notice marks the copyright holder and redistribution rights for review before public release. Its citation record contains a placeholder DOI."]}
    (DESIGN/"portability.json").write_text(json.dumps(report,indent=2)+"\n")
    print("Portability check passed for every array in all four independently rebuilt windows.",flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=["pairs", "indices", "folds", "audit", "portability","all"], nargs="?", default="all")
    args = parser.parse_args()
    if args.stage in ("pairs", "all"):
        create_pairs()
    if args.stage in ("indices", "folds", "all"):
        save_indices(load_pairs())
    if args.stage in ("folds", "all"):
        from study.coverage import prepare_folds
        prepare_folds(load_pairs())
    if args.stage in ("audit", "all"):
        audit_design(load_pairs())
    if args.stage == "portability":
        audit_portability()


if __name__ == "__main__":
    main()
