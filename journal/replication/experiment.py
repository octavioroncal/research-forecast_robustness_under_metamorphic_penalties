"""Paired neural fits and metamorphic checks for the six persistence pilots."""
from __future__ import annotations

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
from dataclasses import dataclass
from functools import lru_cache
import hashlib
import json
import os
from pathlib import Path
import sys
import time

for variable in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "VECLIB_MAXIMUM_THREADS"):
    os.environ[variable] = "1"
os.environ["PICOTA_DEVICE"] = "cpu"

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F
from threadpoolctl import threadpool_limits

from data import (AGRO_HISTORY, INF_HISTORY, PAPER, ROOT, RUNS, WEATHER, WINDOWS,
                  WX_FORECAST, WX_HISTORY, digest, impute, load, save, write_json)

sys.path.insert(0, str(PAPER / "europlatano" / "vendor"))
from picota.framework.control.kan.KAN import KAN
from picota.framework.control.training.TabNetRegressor import TabNetRegressor

SEEDS = (7, 21, 42, 84, 168)
PRIMARY = {"europlatano": "tabnet", "energigran": "kan"}
PENALTY = {"kan": 1., "tabnet": .01}
OTHER = {"kan": "tabnet", "tabnet": "kan"}
EPOCHS = 50
BATCH = 256


@dataclass(frozen=True)
class Variant:
    pilot: int
    parent: str | None
    inputs: str
    target: str
    loss: str = "mse"
    aligned: bool = False


VARIANTS = {
    "directa_sin_origen": Variant(1, None, "zero", "direct"),
    "directa_con_origen": Variant(1, "directa_sin_origen", "origin", "direct"),
    "residual": Variant(2, "directa_con_origen", "origin", "residual"),
    "historia": Variant(3, "residual", "history", "residual"),
    "perdida_mae": Variant(4, "historia", "history", "residual", "mae"),
    "perdida_huber": Variant(4, "historia", "history", "residual", "huber"),
    "historia_meteo": Variant(5, "historia", "weather_history", "residual"),
    "prevision_meteo": Variant(5, "historia_meteo", "weather_forecast", "residual"),
    "reglas_revisadas": Variant(6, None, "", "residual", aligned=True),
}


def variants(case):
    return tuple(name for name, spec in VARIANTS.items() if case == "energigran" or spec.pilot != 5)


def spec_for(case, name):
    if name == "reglas_revisadas":
        parent = "historia" if case == "europlatano" else "prevision_meteo"
        return Variant(6, parent, VARIANTS[parent].inputs, "residual", aligned=True)
    return VARIANTS[name]


@lru_cache(maxsize=1)
def source_fingerprint():
    vendor = PAPER / "europlatano" / "vendor"
    manifest = vendor / "manifest.json"
    for item in json.loads(manifest.read_text())["files"]:
        if digest(vendor / item["path"]) != item["sha256"]:
            raise ValueError("Architecture differs from the vendor manifest")
    sources = [ROOT / "data.py", Path(__file__), manifest]
    return hashlib.sha256("|".join([*(digest(p) for p in sources), torch.__version__]).encode()).hexdigest()


def design_path(case, window):
    return RUNS / "data" / case / f"{window}.npz"


def checkpoint(job):
    case, window, family, name, arm, seed, epochs = job
    base = RUNS / ("smoke" if epochs != EPOCHS else "fits")
    return base / case / window / family / name / arm / f"{seed}.pt"


def validate_checkpoint(path, job):
    fit = torch.load(path, map_location="cpu", weights_only=True)
    ident = (list(job), digest(design_path(job[0], job[1])))
    if (fit["job"], fit["data_sha256"]) != ident or fit["protocol"] not in compatible_protocols():
        raise ValueError(f"Incompatible checkpoint: {path}")
    return fit


@lru_cache(maxsize=1)
def compatible_protocols():
    current = source_fingerprint()
    release = json.loads((ROOT / "protocol-migration.json").read_text())
    if current == release["relocated_protocol"]:
        return {current, release["archived_protocol"]}
    return {current}


@lru_cache(maxsize=8)
def fold(case, window):
    return load(design_path(case, window))


class Features:
    def __init__(self, data, case, spec):
        n, nv, _ = data["splits"]
        lists, names = [data["x"]], data["columns"].tolist()
        current = data["current"] if spec.inputs != "zero" else np.zeros(len(data["y"]))
        lists.append(current[:, None])
        names.append("current")
        if spec.inputs in ("history", "weather_history", "weather_forecast"):
            lists.append(data["history"])
            names.extend(AGRO_HISTORY if case == "europlatano" else INF_HISTORY)
        if spec.inputs in ("weather_history", "weather_forecast"):
            lists.append(data["wx_history"])
            names.extend(WX_HISTORY)
        if spec.inputs == "weather_forecast":
            lists.append(data["wx_forecast"])
            names.extend(WX_FORECAST)
        raw = np.column_stack(lists)
        filled, missing = impute(raw[:n], raw)
        # A stable indicator is kept for all variables that can be absent.
        flags = [i for i, name in enumerate(names) if name in (*AGRO_HISTORY, *INF_HISTORY, *WX_HISTORY)]
        self.filled = torch.from_numpy(filled.astype("float32"))
        self.missing = torch.from_numpy(missing)
        self.low = self.filled[:n].amin(0)
        self.span = self.filled[:n].amax(0) - self.low
        self.span[self.span == 0] = 1
        self.x = torch.cat(((self.filled-self.low)/self.span, self.missing[:, flags].float()), 1)
        self.positions = {name: i for i, name in enumerate(names)}
        self.n = int(n)
        self.val = slice(n, n+nv)
        self.test = slice(n+nv, None)
        self.y = data["y"]
        self.current = torch.from_numpy(data["current"].astype("float32"))
        self.anchor = self.current if spec.target == "residual" else torch.full_like(
            self.current, float(np.median(self.y[:n])))
        self.scale = float(np.ptp(self.y[:n]))
        if not np.isfinite(self.scale) or self.scale <= 0:
            raise ValueError("Constant or invalid training objective")
        self.y_train = torch.from_numpy(self.y[:n].astype("float32")) / self.scale
        residual_abs = np.abs(self.y[:n] - data["current"][:n])
        self.huber_delta = max(float(np.median(residual_abs))/self.scale, .01)
        self.area_floor = max(float(.01*np.diff(np.percentile(self.y[:n], [25, 75]))[0])/self.scale, 1e-6)
        self.tolerance = float(.01*np.diff(np.percentile(self.y[self.val], [25, 75]))[0])

    def transform(self, indices, relation, factor, noise):
        field, mode = relation
        column = self.positions[field]
        original = self.filled[indices, column]
        modified = original + factor*noise if mode == "humidity" else factor*original
        if mode == "humidity":
            eligible = (original >= 0) & (original <= 100) & (modified >= 0) & (modified <= 100)
        else:
            eligible = original > (10 if mode == "irradiance" else 0)
        shifted = self.x[indices].clone()
        shifted[:, column] = (modified-self.low[column])/self.span[column]
        anchor = self.anchor[indices]
        if mode == "linked":
            for field in ("current", "mediana28", "mediana84"):
                pos = self.positions[field]
                old = self.filled[indices, pos]
                scaled = torch.where(self.missing[indices, pos], old, old*factor)
                shifted[:, pos] = (scaled-self.low[pos])/self.span[pos]
            anchor = anchor*factor
        return shifted, anchor, eligible


def contracts(case, aligned, magnitude):
    if case == "europlatano":
        area = "linked" if aligned else "area"
        per_level = ((1.20, 1.10, .02), (1.30, 1.20, .04), (1.40, 1.30, .06))
        rules = (("Area", area), ("Territory.Precipitation", "up"), ("Territory.Humidity", "humidity"))
    elif aligned:
        per_level = ((1.10,), (1.20,), (1.30,))
        rules = ((WX_FORECAST[0], "irradiance"),)
    else:
        per_level = ((1.10, 1.05, .90), (1.20, 1.10, .80), (1.30, 1.15, .70))
        rules = (("Infecar.radiation", "up"), ("cellTemperature", "down"), ("grid", "strict"))
    return tuple(zip(rules, per_level[magnitude]))


class Network(nn.Module):
    def __init__(self, family, features):
        super().__init__()
        self.family = family
        n = features.x.shape[1]
        if family == "kan":
            train = features.x[:features.n]
            # Use the vendored spline layers and select a signed output by removing sigmoid.
            self.net = KAN(n, 0, train.mean(0).tolist(), train.std(0).tolist(), 1)
            self.net.kan[-1] = nn.Identity()
            head = self.net.kan[-2]
            with torch.no_grad():
                head.base_weight.zero_()
                head.spline_weight.zero_()
        else:
            self.net = TabNetRegressor(input_dim=n)
            self.net.output_head[-1] = nn.Identity()
            with torch.no_grad():
                self.net.output_head[0].weight.zero_()
                self.net.output_head[0].bias.zero_()

    def forward(self, x):
        if self.family == "kan":
            return self.net.output(self.net.normalization_layer(x)).flatten()
        return self.net({"t": x}).flatten()


def state_hash(model):
    h = hashlib.sha256()
    for name, tensor in sorted(model.state_dict().items()):
        h.update(name.encode())
        h.update(tensor.detach().contiguous().cpu().numpy().tobytes())
    return h.hexdigest()


def residual(mode, base, follow, factor):
    if mode in ("area", "linked"):
        return (follow-factor*base).abs()
    if mode == "humidity":
        return (follow-base).abs()
    return follow-base if mode == "down" else base-follow


def rule_penalty(net, features, case, aligned, indices, noise):
    xs = [features.x[indices]]
    anchors = [features.anchor[indices]]
    masks, modes = [], []
    for relation, factor in contracts(case, aligned, 0):
        x, anchor, eligible = features.transform(indices, relation, factor, noise)
        xs.append(x)
        anchors.append(anchor)
        masks.append(eligible)
        modes.append((relation[1], factor))
    net.eval()
    predictions = (net(torch.cat(xs)) + torch.cat(anchors)/features.scale).clamp_min(0)
    base, *alternatives = predictions.split(len(indices))
    value = base.new_zeros(())
    for (mode, factor), alternative, applicable in zip(modes, alternatives, masks):
        wrong = residual(mode, base, alternative, factor).clamp_min(0)
        if mode in ("area", "linked"):
            wrong = wrong/(factor*base).abs().clamp_min(features.area_floor)
        value = value + (wrong*applicable).sum()/applicable.sum().clamp_min(1)
    return value/3


@torch.no_grad()
def predict(net, features, x, anchor):
    net.eval()
    delta = torch.cat([net(batch) for batch in x.split(1024)]).numpy().astype(float)
    return np.maximum(anchor.numpy().astype(float) + delta*features.scale, 0)


def worker_setup():
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    torch.use_deterministic_algorithms(True)
    threadpool_limits(limits=1)


def fit_one(job):
    case, window, family, name, arm, seed, epochs = job
    path = checkpoint(job)
    if path.exists():
        fit = validate_checkpoint(path, job)
        return {"job": list(job), "cached": True, "mae": min(fit["history"])}
    spec = spec_for(case, name)
    features = Features(fold(case, window), case, spec)
    torch.manual_seed(seed)
    net = Network(family, features)
    init = state_hash(net)
    optim = torch.optim.Adam(net.parameters(), lr=.0005)
    permutation = torch.Generator().manual_seed(100000+seed)
    noise = torch.Generator().manual_seed(200000+seed)
    history, best, state = [], np.inf, None
    start = time.monotonic()
    for _ in range(epochs):
        batches = list(torch.randperm(features.n, generator=permutation).split(BATCH))
        if len(batches[-1]) == 1:
            batches[-2] = torch.cat(batches[-2:])
            batches.pop()
        for indices in batches:
            net.train()
            optim.zero_grad(set_to_none=True)
            p = net(features.x[indices]) + features.anchor[indices]/features.scale
            actual = features.y_train[indices]
            if spec.loss == "mse":
                loss = F.mse_loss(p, actual)
            elif spec.loss == "mae":
                loss = F.l1_loss(p, actual)
            else:
                loss = F.huber_loss(p, actual, delta=features.huber_delta)
            if arm == "M":
                z = torch.randn(len(indices), generator=noise)
                loss = loss + PENALTY[family]*rule_penalty(net, features, case, spec.aligned, indices, z)
            if not torch.isfinite(loss):
                raise FloatingPointError(f"Nonfinite training loss: {job}")
            loss.backward()
            optim.step()
        val_pred = predict(net, features, features.x[features.val], features.anchor[features.val])
        score = float(np.abs(val_pred-features.y[features.val]).mean())
        if not np.isfinite(score):
            raise FloatingPointError(f"Nonfinite validation MAE: {job}")
        history.append(score)
        if score < best:
            state = {key: value.detach().clone() for key, value in net.state_dict().items()}
            best = score
    path.parent.mkdir(parents=True, exist_ok=True)
    staging = path.with_suffix(".partial.pt")
    result = {"job": list(job), "data_sha256": digest(design_path(case, window)),
              "protocol": source_fingerprint(), "initial_sha256": init, "state": state,
              "history": history, "selected_epoch": int(np.argmin(history))+1,
              "seconds": time.monotonic()-start}
    torch.save(result, staging)
    staging.replace(path)
    return {"job": list(job), "mae": best, "epoch": result["selected_epoch"],
            "seconds": round(result["seconds"], 2)}


def primary_jobs():
    return [(case, window, PRIMARY[case], variant, arm, seed, EPOCHS)
            for case, windows in WINDOWS.items() for window in windows for variant in variants(case)
            for arm in (("M",) if spec_for(case, variant).aligned else ("S", "M")) for seed in SEEDS]


def run_jobs(jobs, workers, stage):
    completed = 0
    with ProcessPoolExecutor(max_workers=workers, initializer=worker_setup) as pool:
        futures = [pool.submit(fit_one, job) for job in jobs]
        for f in as_completed(futures):
            result = f.result()
            completed += 1
            write_json(RUNS / f"progress-{stage}.json", {"stage": stage, "completed": completed, "total": len(jobs)})
            print(json.dumps(result), flush=True)


def evaluate(job):
    case, window, family, name, arm, seed, _ = job
    fit = validate_checkpoint(checkpoint(job), job)
    spec = spec_for(case, name)
    data = fold(case, window)
    features = Features(data, case, spec)
    torch.manual_seed(seed)
    net = Network(family, features)
    net.load_state_dict(fit["state"])
    test = np.arange(len(data["y"]))[features.test]
    original = predict(net, features, features.x[test], features.anchor[test])
    arrays = {"pred": original, "id": data["example_id"][test], "y": data["y"][test],
              "target": data["target"][test], "daytime": data["daytime"][test],
              "persistence": data["current"][test]}
    n = len(test)
    seed_window = int(window.replace("-", ""))
    noise = torch.randn((2, n), generator=torch.Generator().manual_seed(500000+seed_window))
    for suite in (False, True):
        if suite and spec.inputs not in ("history", "weather_forecast"):
            continue
        if suite and case == "energigran" and spec.inputs != "weather_forecast":
            continue
        results, names, deltas, applicable = [], [], [], []
        for mag in (1, 2):
            for relation, factor in contracts(case, suite, mag):
                x, anchor, eligible = features.transform(test, relation, factor, noise[mag-1])
                follow = predict(net, features, x, anchor)
                mode = relation[1]
                diff = residual(mode, torch.from_numpy(original), torch.from_numpy(follow), factor).numpy()
                failure = diff >= -features.tolerance if mode == "strict" else diff > features.tolerance
                results.append(failure & eligible.numpy())
                applicable.append(eligible.numpy())
                deltas.append(follow-original)
                names.append(f"{relation[0]}@{factor:g}")
        label = "revisada" if suite else "original"
        arrays.update({f"rule_{label}": np.asarray(names), f"eligible_{label}": np.stack(applicable, 1),
                       f"failed_{label}": np.stack(results, 1), f"change_{label}": np.stack(deltas, 1)})
    if not np.isfinite(original).all():
        raise FloatingPointError("Nonfinite test forecast")
    path = checkpoint(job)
    dest = RUNS / "predictions" / path.relative_to(RUNS / "fits").with_suffix(".npz")
    save(dest, **arrays)
    return dest


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("stage", choices=["smoke", "train"])
    p.add_argument("--workers", type=int, default=6)
    args = p.parse_args()
    if args.stage == "smoke":
        jobs = [(case, windows[0], PRIMARY[case], name, arm, 7, 1)
                for case, windows in WINDOWS.items() for name, arm in (("directa_con_origen", "S"), ("reglas_revisadas", "M"))]
    else:
        jobs = primary_jobs()
    run_jobs(jobs, args.workers, args.stage)
