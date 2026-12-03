# Preprocessing Notes (Energigran)

## Scope

This note summarizes how the included final Energigran table was produced in the original project pipeline.

## Pipeline summary

Detected operations:

1. Parse JSONL lines and validate shape.
2. Filter records before `2020-01-01T00:00:00Z`.
3. Bucket records by UTC hour.
4. Retain hourly generation, grid exchange and consumption in Wh.
5. Aggregate meteorological variables.
6. Emit TSV with stable output columns.

## Reproducibility note

The release is focused on reproducing training and evaluation over the published final TSV.
