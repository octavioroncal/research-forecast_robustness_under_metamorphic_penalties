# Relaciones revisadas

**Europlátano** · MAE en kg

| Variante | MAE S | MAE M | MAE persistencia | M frente a S | M frente a persistencia | M frente al control | Fallos S / M (%) |
|---|---:|---:|---:|---:|---:|---:|---:|
| reglas revisadas | 465,770 | 477,377 | 511,025 | -11,607 [-21,604 a -0,761] | 33,648 [20,555 a 49,379] | 20,139 [9,084 a 32,854] | 36,181 / 22,810 |

Los cambios absolutos de la predicción se expresan en kg.

| Variante | Regla | Fallos S / evaluaciones | Fallos M / evaluaciones | Cambio absoluto medio S / M |
|---|---|---:|---:|---:|
| reglas revisadas | Area@1.3 | 238812 / 323800 | 148065 / 323800 | 231,407 / 232,920 |
| reglas revisadas | Area@1.4 | 253880 / 323800 | 164716 / 323800 | 306,828 / 309,023 |
| reglas revisadas | Territory.Humidity@0.04 | 23 / 323305 | 2 / 323305 | 0,130 / 0,044 |
| reglas revisadas | Territory.Humidity@0.06 | 79 / 323350 | 16 / 323350 | 0,196 / 0,066 |
| reglas revisadas | Territory.Precipitation@1.2 | 7249 / 56230 | 3546 / 56230 | 10,130 / 5,959 |
| reglas revisadas | Territory.Precipitation@1.3 | 8916 / 56230 | 4532 / 56230 | 14,835 / 8,806 |

### Comparación de las dos penalizaciones

| Conjunto y regla | Fallos M original / evaluaciones | Fallos M revisada / evaluaciones |
|---|---:|---:|
| original/Area@1.3 | 175855 / 323800 | 291161 / 323800 |
| original/Area@1.4 | 178059 / 323800 | 297735 / 323800 |
| original/Territory.Humidity@0.04 | 33 / 323305 | 2 / 323305 |
| original/Territory.Humidity@0.06 | 70 / 323350 | 16 / 323350 |
| original/Territory.Precipitation@1.2 | 4423 / 56230 | 3546 / 56230 |
| original/Territory.Precipitation@1.3 | 5377 / 56230 | 4532 / 56230 |
| revisada/Area@1.3 | 187266 / 323800 | 148065 / 323800 |
| revisada/Area@1.4 | 194508 / 323800 | 164716 / 323800 |
| revisada/Territory.Humidity@0.04 | 33 / 323305 | 2 / 323305 |
| revisada/Territory.Humidity@0.06 | 70 / 323350 | 16 / 323350 |
| revisada/Territory.Precipitation@1.2 | 4423 / 56230 | 3546 / 56230 |
| revisada/Territory.Precipitation@1.3 | 5377 / 56230 | 4532 / 56230 |

**Infecar** · MAE en Wh

| Variante | MAE S | MAE M | MAE persistencia | M frente a S | M frente a persistencia | M frente al control | Fallos S / M (%) |
|---|---:|---:|---:|---:|---:|---:|---:|
| reglas revisadas | 442,415 | 442,557 | 487,857 | -0,142 [-7,207 a 7,491] | 45,301 [-3,319 a 97,789] | 3,267 [-7,677 a 14,215] | 45,015 / 0,000 |

### Horas diurnas

| Variante | MAE S (Wh) | MAE M (Wh) | MAE persistencia (Wh) |
|---|---:|---:|---:|
| reglas revisadas | 957,357 | 958,543 | 1079,644 |

Los cambios absolutos de la predicción se expresan en Wh.

| Variante | Regla | Fallos S / evaluaciones | Fallos M / evaluaciones | Cambio absoluto medio S / M |
|---|---|---:|---:|---:|
| reglas revisadas | Infecar.radiation_forecast@1.2 | 3489 / 8325 | 0 / 8325 | 33,250 / 6,148 |
| reglas revisadas | Infecar.radiation_forecast@1.3 | 4006 / 8325 | 0 / 8325 | 49,150 / 8,963 |

### Comparación de las dos penalizaciones

| Conjunto y regla | Fallos M original / evaluaciones | Fallos M revisada / evaluaciones |
|---|---:|---:|
| original/Infecar.radiation@1.2 | 0 / 13070 | 4065 / 13070 |
| original/Infecar.radiation@1.3 | 0 / 13070 | 4353 / 13070 |
| original/cellTemperature@1.1 | 0 / 13085 | 0 / 13085 |
| original/cellTemperature@1.15 | 0 / 13085 | 0 / 13085 |
| original/grid@0.7 | 11297 / 11825 | 11825 / 11825 |
| original/grid@0.8 | 11767 / 11825 | 11825 / 11825 |
| revisada/Infecar.radiation_forecast@1.2 | 4067 / 8325 | 0 / 8325 |
| revisada/Infecar.radiation_forecast@1.3 | 4428 / 8325 | 0 / 8325 |

Las cifras entre corchetes son intervalos percentiles corregidos dentro de la familia principal del caso. Los resultados por regla, incluidos sus denominadores y las magnitudes de respuesta, están en [metricas.json](metricas.json).
