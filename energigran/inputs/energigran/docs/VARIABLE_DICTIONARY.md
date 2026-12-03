# Variable Dictionary (Energigran)

## Dataset: `data/energigran/energigran.tsv`

| Column | Type | Unit / Encoding | Description | Missing values |
|---|---|---|---|---|
| `instant` | datetime | ISO-8601 UTC (`...Z`) | Timestamp at hourly resolution. | 0 |
| `generation` | float | Wh | Energy generated in the hourly interval. | 0 |
| `grid` | float | Wh | Grid exchange in the hourly interval. | 0 |
| `consumption` | float | Wh | Energy consumed in the hourly interval. | 0 |
| `Infecar.radiation` | float | source meteo unit (likely W/m²) | Mean radiation for hourly bucket. | 31 |
| `Infecar.temperature` | float | °C (inferred) | Mean environmental temperature for hourly bucket. | 31 |
| `cellTemperature` | float | °C (inferred) | Mean PV cell temperature for hourly bucket. | 31 |

## Convention summary

- Missing textual values are represented as empty string in TSV.
- Decimal separator is dot (`.`).
- No quoting assumptions required beyond standard TSV parsing.
