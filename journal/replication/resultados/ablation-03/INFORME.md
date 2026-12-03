# Historial reciente

**Europlátano** · MAE en kg

| Variante | MAE S | MAE M | MAE persistencia | M frente a S | M frente a persistencia | M frente al control | Fallos S / M (%) |
|---|---:|---:|---:|---:|---:|---:|---:|
| historial reciente | 465,770 | 497,516 | 511,025 | -31,746 [-41,325 a -22,680] | 13,509 [-1,277 a 28,665] | 8,910 [0,762 a 16,742] | 40,023 / 25,863 |

Los cambios absolutos de la predicción se expresan en kg.

| Variante | Regla | Fallos S / evaluaciones | Fallos M / evaluaciones | Cambio absoluto medio S / M |
|---|---|---:|---:|---:|
| historial reciente | Area@1.3 | 270825 / 323800 | 175855 / 323800 | 51,327 / 34,195 |
| historial reciente | Area@1.4 | 275922 / 323800 | 178059 / 323800 | 67,424 / 45,003 |
| historial reciente | Territory.Humidity@0.04 | 23 / 323305 | 33 / 323305 | 0,130 / 0,060 |
| historial reciente | Territory.Humidity@0.06 | 79 / 323350 | 70 / 323350 | 0,196 / 0,091 |
| historial reciente | Territory.Precipitation@1.2 | 7249 / 56230 | 4423 / 56230 | 10,130 / 6,098 |
| historial reciente | Territory.Precipitation@1.3 | 8916 / 56230 | 5377 / 56230 | 14,835 / 8,994 |

**Infecar** · MAE en Wh

| Variante | MAE S | MAE M | MAE persistencia | M frente a S | M frente a persistencia | M frente al control | Fallos S / M (%) |
|---|---:|---:|---:|---:|---:|---:|---:|
| historial reciente | 443,559 | 445,678 | 487,857 | -2,119 [-13,320 a 7,385] | 42,179 [-10,611 a 99,635] | 20,535 [-17,299 a 50,468] | 42,276 / 30,128 |

### Horas diurnas

| Variante | MAE S (Wh) | MAE M (Wh) | MAE persistencia (Wh) |
|---|---:|---:|---:|
| historial reciente | 958,616 | 967,424 | 1079,644 |

Los cambios absolutos de la predicción se expresan en Wh.

| Variante | Regla | Fallos S / evaluaciones | Fallos M / evaluaciones | Cambio absoluto medio S / M |
|---|---|---:|---:|---:|
| historial reciente | Infecar.radiation@1.2 | 3846 / 13070 | 0 / 13070 | 31,387 / 5,400 |
| historial reciente | Infecar.radiation@1.3 | 4184 / 13070 | 0 / 13070 | 45,886 / 7,888 |
| historial reciente | cellTemperature@1.1 | 182 / 13085 | 0 / 13085 | 20,160 / 37,401 |
| historial reciente | cellTemperature@1.15 | 251 / 13085 | 0 / 13085 | 30,277 / 55,990 |
| historial reciente | grid@0.7 | 11825 / 11825 | 11207 / 11825 | 41,527 / 4,884 |
| historial reciente | grid@0.8 | 11825 / 11825 | 11678 / 11825 | 27,639 / 3,111 |

Las cifras entre corchetes son intervalos percentiles corregidos dentro de la familia principal del caso. Los resultados por regla, incluidos sus denominadores y las magnitudes de respuesta, están en [metricas.json](metricas.json).
