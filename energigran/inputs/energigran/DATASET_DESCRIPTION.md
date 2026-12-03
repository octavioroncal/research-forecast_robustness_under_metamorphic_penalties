# DATASET DESCRIPTION (Energigran)

## 1. Detailed dataset description

This artifact publishes a single final tabular dataset for the **Energigran** Picota case study.

- Format: UTF-8 TSV with header row.
- Temporal resolution: hourly.
- Typical runner objective: `generation` prediction at +24h horizon.

## 2. Data origin

Origin identified in the Picota project:

- final Energigran training table,
- internal conversion and aggregation pipeline (JSONL -> TSV),
- Energigran experiment runner.

## 3. Published payload

- `data/energigran/energigran.tsv`: final training and evaluation table.

## 4. Applied preprocessing

Based on the internal Energigran conversion pipeline:

1. parse JSONL lines and validate structure,
2. apply temporal filtering with `ts >= 2020-01-01T00:00:00Z`,
3. aggregate records by UTC hour,
4. retain hourly generation, grid exchange and consumption in Wh,
5. aggregate meteorological variables using hourly means,
6. export the TSV schema.

## 5. Main file description

- `data/energigran/energigran.tsv`
  - rows: 6,253
  - columns: 7
  - UTC range: 2024-04-17T11:00:00Z to 2025-01-30T09:00:00Z

## 6. Variable dictionary / schema

See:

- `docs/VARIABLE_DICTIONARY.md`
- `docs/data_profile.json`

## 7. Partitions (train/validation/test)

No fixed split files are provided.

The runner generates splits dynamically using a seed:

- default ratios: `train=0.64`, `val=0.16`, `test=0.20`,
- default seed: `42`.

Prediction horizon:

- Energigran: `+24h`.

## 8. Units, missing values, and conventions

- `instant`: UTC ISO-8601 with `Z` suffix.
- field separator: tab (`\t`).
- decimal separator: dot (`.`).
- missing values:
  - 31 missing values in meteorological columns (`Infecar.radiation`, `Infecar.temperature`, `cellTemperature`),
  - 0 missing values in all other columns.

Units:

- `generation`, `grid`, `consumption`: Wh. The plant has 179 kW installed capacity.
- `Infecar.radiation`: source meteorological unit (likely W/m²; confirm before final publication).
- `Infecar.temperature`, `cellTemperature`: °C.

## 9. Biases and limitations

- Single-case-study dataset (limited generalization).
- Time coverage is bounded to a specific operational window.
