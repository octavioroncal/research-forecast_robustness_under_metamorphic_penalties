# Función de pérdida

**Europlátano** · MAE en kg

| Variante | MAE S | MAE M | MAE persistencia | M frente a S | M frente a persistencia | M frente al control | Fallos S / M (%) |
|---|---:|---:|---:|---:|---:|---:|---:|
| pérdida absoluta | 438,021 | 438,783 | 511,025 | -0,761 [-5,429 a 3,206] | 72,243 [59,006 a 85,546] | 58,734 [52,674 a 65,407] | 43,851 / 40,889 |
| pérdida Huber | 443,339 | 561,719 | 511,025 | -118,380 [-139,327 a -101,498] | -50,694 [-73,418 a -31,735] | -64,203 [-87,524 a -44,854] | 42,780 / 22,387 |

Los cambios absolutos de la predicción se expresan en kg.

| Variante | Regla | Fallos S / evaluaciones | Fallos M / evaluaciones | Cambio absoluto medio S / M |
|---|---|---:|---:|---:|
| pérdida absoluta | Area@1.3 | 300214 / 323800 | 279637 / 323800 | 48,912 / 57,322 |
| pérdida absoluta | Area@1.4 | 306823 / 323800 | 287223 / 323800 | 63,659 / 74,904 |
| pérdida absoluta | Territory.Humidity@0.04 | 5 / 323305 | 7 / 323305 | 0,074 / 0,064 |
| pérdida absoluta | Territory.Humidity@0.06 | 22 / 323350 | 49 / 323350 | 0,112 / 0,096 |
| pérdida absoluta | Territory.Precipitation@1.2 | 4274 / 56230 | 3586 / 56230 | 5,474 / 5,030 |
| pérdida absoluta | Territory.Precipitation@1.3 | 5518 / 56230 | 4687 / 56230 | 8,012 / 7,386 |
| pérdida Huber | Area@1.3 | 291534 / 323800 | 152829 / 323800 | 50,516 / 6,401 |
| pérdida Huber | Area@1.4 | 297378 / 323800 | 154849 / 323800 | 65,744 / 8,465 |
| pérdida Huber | Territory.Humidity@0.04 | 28 / 323305 | 0 / 323305 | 0,099 / 0,043 |
| pérdida Huber | Territory.Humidity@0.06 | 98 / 323350 | 0 / 323350 | 0,150 / 0,065 |
| pérdida Huber | Territory.Precipitation@1.2 | 5564 / 56230 | 3215 / 56230 | 6,450 / 8,037 |
| pérdida Huber | Territory.Precipitation@1.3 | 7191 / 56230 | 4035 / 56230 | 9,456 / 12,056 |

**Infecar** · MAE en Wh

| Variante | MAE S | MAE M | MAE persistencia | M frente a S | M frente a persistencia | M frente al control | Fallos S / M (%) |
|---|---:|---:|---:|---:|---:|---:|---:|
| pérdida absoluta | 450,444 | 451,308 | 487,857 | -0,864 [-6,407 a 4,252] | 36,549 [-3,809 a 79,215] | -5,630 [-25,887 a 16,950] | 41,062 / 33,270 |
| pérdida Huber | 450,396 | 451,117 | 487,857 | -0,721 [-12,143 a 10,087] | 36,741 [-5,601 a 82,506] | -5,438 [-25,224 a 15,376] | 42,292 / 30,889 |

### Horas diurnas

| Variante | MAE S (Wh) | MAE M (Wh) | MAE persistencia (Wh) |
|---|---:|---:|---:|
| pérdida absoluta | 985,575 | 988,763 | 1079,644 |
| pérdida Huber | 979,232 | 986,563 | 1079,644 |

Los cambios absolutos de la predicción se expresan en Wh.

| Variante | Regla | Fallos S / evaluaciones | Fallos M / evaluaciones | Cambio absoluto medio S / M |
|---|---|---:|---:|---:|
| pérdida absoluta | Infecar.radiation@1.2 | 3545 / 13070 | 613 / 13070 | 24,036 / 4,022 |
| pérdida absoluta | Infecar.radiation@1.3 | 3908 / 13070 | 1010 / 13070 | 34,644 / 5,524 |
| pérdida absoluta | cellTemperature@1.1 | 8 / 13085 | 0 / 13085 | 11,511 / 18,234 |
| pérdida absoluta | cellTemperature@1.15 | 80 / 13085 | 0 / 13085 | 17,298 / 27,375 |
| pérdida absoluta | grid@0.7 | 11825 / 11825 | 11824 / 11825 | 18,841 / 4,311 |
| pérdida absoluta | grid@0.8 | 11825 / 11825 | 11825 / 11825 | 13,081 / 2,789 |
| pérdida Huber | Infecar.radiation@1.2 | 3717 / 13070 | 0 / 13070 | 24,410 / 2,404 |
| pérdida Huber | Infecar.radiation@1.3 | 4110 / 13070 | 0 / 13070 | 35,351 / 3,585 |
| pérdida Huber | cellTemperature@1.1 | 232 / 13085 | 0 / 13085 | 12,845 / 23,283 |
| pérdida Huber | cellTemperature@1.15 | 416 / 13085 | 0 / 13085 | 19,304 / 35,045 |
| pérdida Huber | grid@0.7 | 11825 / 11825 | 11644 / 11825 | 29,968 / 4,503 |
| pérdida Huber | grid@0.8 | 11825 / 11825 | 11819 / 11825 | 20,647 / 2,804 |

Las cifras entre corchetes son intervalos percentiles corregidos dentro de la familia principal del caso. Los resultados por regla, incluidos sus denominadores y las magnitudes de respuesta, están en [metricas.json](metricas.json).
