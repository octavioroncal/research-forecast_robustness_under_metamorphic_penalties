# Forecast robustness under metamorphic penalties

Evidence from banana production and photovoltaic generation. The study evaluates metamorphic penalties for 24-hour generation forecasts at Infecar and 28-day banana production forecasts at Europlátano. It compares rule failures, signed forecast responses and paired error on observed outcomes.

## Article and replication

| Material | Location |
| --- | --- |
| Manuscript | [PDF](artifacts/manuscript.pdf) · [LaTeX source](journal/manuscript.tex) |
| Portable replication package | [ZIP](artifacts/picota-v3-replication.zip) · [SHA-256 checksums](artifacts/SHA256SUMS) |
| Experiment code and instructions | [Replication guide](journal/replication/README.md) |
| Results and table inputs | [Aggregate results](journal/replication/resultados/INFORME.md) · [Robustness reanalysis](journal/replication/resultados/reanalisis-robustez.json) |
| Cohorts and input checksums | [Design manifest](journal/replication/design-manifest.json) |

## Verify and build

From the repository root, use Python 3 and Tectonic to check the published tables, compile the LaTeX and regenerate the distribution archives.

```sh
python3 journal/replication/generate_tables.py --check
./build.sh
python3 journal/replication/build_replication_packages.py
```

Table generation uses the supplied frozen aggregates. For full training, see the [replication guide](journal/replication/README.md) for the pinned environment and the source files required. The Europlátano public dataset identifier is pending. The Infecar observations require authorised access through the [Energigran data record](https://doi.org/10.5281/zenodo.19093945).

The `europlatano/` and `energigran/` directories contain input adapters, required model sources and dataset documentation. See the [architecture source notice](europlatano/vendor/LICENSE.md) for the provenance and redistribution terms of the included model modules.

## Cite this version

Roncal Andrés, O., Hernández-Cabrera, J. J., Évora-Gómez, J., Gálvez, J. H., Caballero, M., and Plácido, A. M. (2026). *Replication materials for Forecast robustness under metamorphic penalties. Evidence from banana production and photovoltaic generation*. [Version 1.0.0 on GitHub](https://github.com/octavioroncal/research-forecast_robustness_under_metamorphic_penalties/tree/v1.0.0). [Citation metadata](CITATION.cff)
