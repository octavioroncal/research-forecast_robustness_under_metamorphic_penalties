# Replication package

This directory contains the main experiment for the companion paper on 28-day banana production and 24-hour photovoltaic generation forecasts. It includes the training and evaluation programs, frozen aggregate results and the LaTeX table generator. The design has 600 primary fits, 140 second-architecture fits and 20 fits for the Europlátano temporal reserve. The five paired seeds are 7, 21, 42, 84 and 168.

- [Original aggregate report](resultados/INFORME.md), [forecast metrics](resultados/metricas.json), [robustness reanalysis](resultados/reanalisis-robustez.json), [validation selection](resultados/seleccion-validacion.json) and [verification inventory](resultados/verificacion.json).
- [Data and partition manifest](design-manifest.json), [measurement units](procedencia-unidades.md) and [checkpoint migration record](protocol-migration.json).

## Inputs

| Case | Source file | Access |
|---|---|---|
| Europlátano | `europlatano-v1.0.0.zip`, SHA-256 `5123ed800fbe8e7fc911d4812994532d5e6c7c426e354e9f435b67d8e2e7d89d` | Public repository identifier pending |
| Infecar | `energigran.tsv`, SHA-256 `231cd7516cf97f14166e1d0feae3d62788c364d948868269753dcea631fdd335` | Request authorised access from the dataset record |

The archive includes code, dependency pins, source metadata, aggregate outputs and manuscript tables. The source data, row-level derivatives and model checkpoints are supplied separately. Supply the versioned source files separately when fitting models. [Restricted Energigran record](https://doi.org/10.5281/zenodo.19093945)

## Check the archive and rebuild the manuscript tables

Run from `journal/replication/`. The archive check applies to an extracted distribution, which supplies `SHA256SUMS`.

```sh
python3 verify_release.py --archive
python3 generate_tables.py --check
python3 generate_tables.py
```

The tables use frozen aggregate results and can be generated without either source dataset. The separate LaTeX ZIP contains the files needed to compile `manuscript.tex` with Tectonic.

The distribution file is `picota-v3-replication.zip`. The manuscript cites [version 1.0.0 of the public repository](https://github.com/octavioroncal/research-forecast_robustness_under_metamorphic_penalties/tree/v1.0.0). For MAE and paired intervals, see [metricas.json](resultados/metricas.json). For Infecar's radiation tolerance and signed responses, and for Europlátano's comparisons of area transformations on the same fits, see [reanalisis-robustez.json](resultados/reanalisis-robustez.json). The ablation outputs are grouped under `resultados/ablation-01` to `resultados/ablation-06`. The weather-only comparisons are in [meteorologia.json](resultados/ablation-05/meteorologia.json).

## Reproduce the experiment

Use Python 3.12 and the pinned dependencies. The reference run used Python 3.12.6 and CPU on macOS arm64. Use a fresh run directory for a fresh fit. A run starts by verifying the supplied source and frozen split membership, then trains the primary models, fixes candidate selection on validation, and fits the selected configurations and controls on the secondary architectures and reserve. The reserve is prepared after selection.

```sh
python3 -m pip install -r requirements.txt
python3 pipeline.py --run-dir runs/fresh \
  --europlatano /path/to/europlatano-v1.0.0.zip \
  --infecar /path/to/energigran.tsv --workers 8
python3 verify_release.py --design runs/fresh/data --results runs/fresh/results
```

Run Europlátano independently with `--case europlatano` and omit the Infecar input. For Infecar alone, use `--case energigran` and omit the Europlátano input. Pass the same case to `verify_release.py` for a single-case run. The stages `prepare`, `train` and `analyze` can be executed in order under the same run directory. Repeating the command reuses compatible checkpoints. Exact aggregate and byte-level comparisons apply to the pinned reference environment.

To rescore retained compatible checkpoints, place the frozen `data/` and `fits/` directories under the chosen run directory and use `pipeline.py --stage replay --run-dir runs/replay`. This reconstructs predictions and rule checks without a training step. The migrated checkpoint reader validates the recorded job, partition hash and training protocol. The output of either route is in the run directory's `results/`. To generate manuscript tables from a complete replay, use `generate_tables.py --results runs/replay/results`.

## Reanalyse saved predictions

The full run and checkpoint replay both run the robustness reanalysis after scoring. A run that already has the frozen designs, predictions and original aggregate results can start at this step.

```sh
python3 pipeline.py --stage reanalysis --run-dir runs
python3 verify_release.py --design runs/data --results runs/results
python3 generate_tables.py --results runs/results --check
```

The reanalysis checks the design hashes and reconciles each rule and magnitude with the archived eligible counts and failures. Its output includes the chronology and overlap counts, all-hour and daylight results, signed responses by magnitude, the paired failure-rate intervals and the two area transformations on the same models. The confidence intervals for failure-rate differences are pointwise. The original MAE intervals use simultaneous coverage within their stated families.

Use the same `--case` as the run directory when reanalysing a single case. Table generation uses the full set of frozen aggregates. For Infecar, the input record above provides the access request route for reproducing the prediction-level analysis. The distribution includes aggregate results and excludes the restricted observations, predictions and fitted weights.

The generation, grid exchange and consumption measurements are in Wh. Europlátano production is in kg. The installed PV capacity is 179 kW. The [Energigran variable dictionary](../../energigran/inputs/energigran/docs/VARIABLE_DICTIONARY.md) describes `Infecar.radiation` as an hourly mean. Its unit and sensor plane are unconfirmed, so eligibility for the revised rule uses the threshold of 10 on the recorded scale. The local weather models use the UTC month of the forecast origin. The forecasts assume the origin observations are available at issue. Daylight uses the midpoint of the target hour and approximate site coordinates. [Solar-position equations](https://www.gml.noaa.gov/grad/solcalc/solareqns.PDF)

## Build distribution archives

From a repository checkout, run `python3 build_replication_packages.py` from this directory. The two archives go under `build/`.
