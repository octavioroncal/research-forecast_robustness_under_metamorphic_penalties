# Corrección de persistencia

**Europlátano** · MAE en kg

| Variante | MAE S | MAE M | MAE persistencia | M frente a S | M frente a persistencia | M frente al control | Fallos S / M (%) |
|---|---:|---:|---:|---:|---:|---:|---:|
| corrección residual | 481,968 | 506,426 | 511,025 | -24,459 [-32,260 a -14,935] | 4,599 [-8,400 a 18,938] | 7,980 [0,108 a 18,370] | 39,614 / 27,595 |

Los cambios absolutos de la predicción se expresan en kg.

| Variante | Regla | Fallos S / evaluaciones | Fallos M / evaluaciones | Cambio absoluto medio S / M |
|---|---|---:|---:|---:|
| corrección residual | Area@1.3 | 267740 / 323800 | 187753 / 323800 | 51,209 / 23,680 |
| corrección residual | Area@1.4 | 272919 / 323800 | 190504 / 323800 | 67,507 / 31,037 |
| corrección residual | Territory.Humidity@0.04 | 34 / 323305 | 19 / 323305 | 0,156 / 0,078 |
| corrección residual | Territory.Humidity@0.06 | 113 / 323350 | 71 / 323350 | 0,236 / 0,117 |
| corrección residual | Territory.Precipitation@1.2 | 7328 / 56230 | 4399 / 56230 | 10,507 / 6,212 |
| corrección residual | Territory.Precipitation@1.3 | 9127 / 56230 | 5442 / 56230 | 15,427 / 9,205 |

**Infecar** · MAE en Wh

| Variante | MAE S | MAE M | MAE persistencia | M frente a S | M frente a persistencia | M frente al control | Fallos S / M (%) |
|---|---:|---:|---:|---:|---:|---:|---:|
| corrección residual | 469,313 | 466,213 | 487,857 | 3,100 [-11,490 a 17,559] | 21,644 [-28,881 a 70,847] | 14,189 [-28,239 a 57,010] | 43,343 / 29,796 |

### Horas diurnas

| Variante | MAE S (Wh) | MAE M (Wh) | MAE persistencia (Wh) |
|---|---:|---:|---:|
| corrección residual | 997,997 | 1002,144 | 1079,644 |

Los cambios absolutos de la predicción se expresan en Wh.

| Variante | Regla | Fallos S / evaluaciones | Fallos M / evaluaciones | Cambio absoluto medio S / M |
|---|---|---:|---:|---:|
| corrección residual | Infecar.radiation@1.2 | 3861 / 13070 | 11 / 13070 | 39,371 / 5,231 |
| corrección residual | Infecar.radiation@1.3 | 4260 / 13070 | 45 / 13070 | 58,007 / 7,485 |
| corrección residual | cellTemperature@1.1 | 501 / 13085 | 0 / 13085 | 26,064 / 46,435 |
| corrección residual | cellTemperature@1.15 | 651 / 13085 | 0 / 13085 | 39,379 / 69,980 |
| corrección residual | grid@0.7 | 11825 / 11825 | 11039 / 11825 | 51,846 / 6,003 |
| corrección residual | grid@0.8 | 11825 / 11825 | 11538 / 11825 | 34,966 / 3,916 |

Las cifras entre corchetes son intervalos percentiles corregidos dentro de la familia principal del caso. Los resultados por regla, incluidos sus denominadores y las magnitudes de respuesta, están en [metricas.json](metricas.json).
