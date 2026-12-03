# Predicción directa con el valor de origen

**Europlátano** · MAE en kg

| Variante | MAE S | MAE M | MAE persistencia | M frente a S | M frente a persistencia | M frente al control | Fallos S / M (%) |
|---|---:|---:|---:|---:|---:|---:|---:|
| directa sin origen | 554,006 | 571,995 | 511,025 | -17,989 [-32,731 a -6,039] | -60,970 [-79,289 a -40,718] | — | 42,358 / 33,081 |
| directa con origen | 478,662 | 514,407 | 511,025 | -35,744 [-45,358 a -26,614] | -3,381 [-18,727 a 13,976] | 57,588 [43,968 a 68,972] | 42,972 / 32,814 |

Los cambios absolutos de la predicción se expresan en kg.

| Variante | Regla | Fallos S / evaluaciones | Fallos M / evaluaciones | Cambio absoluto medio S / M |
|---|---|---:|---:|---:|
| directa sin origen | Area@1.3 | 285458 / 323800 | 219802 / 323800 | 136,155 / 149,621 |
| directa sin origen | Area@1.4 | 292680 / 323800 | 231526 / 323800 | 177,378 / 196,184 |
| directa sin origen | Territory.Humidity@0.04 | 161 / 323305 | 42 / 323305 | 0,208 / 0,126 |
| directa sin origen | Territory.Humidity@0.06 | 497 / 323350 | 146 / 323350 | 0,315 / 0,191 |
| directa sin origen | Territory.Precipitation@1.2 | 7570 / 56230 | 6225 / 56230 | 14,042 / 12,382 |
| directa sin origen | Territory.Precipitation@1.3 | 9485 / 56230 | 7611 / 56230 | 20,701 / 18,356 |
| directa con origen | Area@1.3 | 290809 / 323800 | 222977 / 323800 | 66,773 / 69,830 |
| directa con origen | Area@1.4 | 296644 / 323800 | 227470 / 323800 | 87,190 / 91,811 |
| directa con origen | Territory.Humidity@0.04 | 71 / 323305 | 15 / 323305 | 0,170 / 0,113 |
| directa con origen | Territory.Humidity@0.06 | 206 / 323350 | 45 / 323350 | 0,257 / 0,171 |
| directa con origen | Territory.Precipitation@1.2 | 7460 / 56230 | 4945 / 56230 | 11,086 / 9,672 |
| directa con origen | Territory.Precipitation@1.3 | 9302 / 56230 | 6146 / 56230 | 16,316 / 14,315 |

**Infecar** · MAE en Wh

| Variante | MAE S | MAE M | MAE persistencia | M frente a S | M frente a persistencia | M frente al control | Fallos S / M (%) |
|---|---:|---:|---:|---:|---:|---:|---:|
| directa sin origen | 517,803 | 514,300 | 487,857 | 3,502 [-6,311 a 14,293] | -26,443 [-92,712 a 35,987] | — | 30,702 / 15,358 |
| directa con origen | 485,262 | 480,402 | 487,857 | 4,860 [-3,858 a 14,441] | 7,455 [-40,612 a 53,780] | 33,898 [8,378 a 62,978] | 31,925 / 16,935 |

### Horas diurnas

| Variante | MAE S (Wh) | MAE M (Wh) | MAE persistencia (Wh) |
|---|---:|---:|---:|
| directa sin origen | 1106,640 | 1091,011 | 1079,644 |
| directa con origen | 1046,490 | 1036,479 | 1079,644 |

Los cambios absolutos de la predicción se expresan en Wh.

| Variante | Regla | Fallos S / evaluaciones | Fallos M / evaluaciones | Cambio absoluto medio S / M |
|---|---|---:|---:|---:|
| directa sin origen | Infecar.radiation@1.2 | 506 / 13070 | 2 / 13070 | 27,888 / 37,081 |
| directa sin origen | Infecar.radiation@1.3 | 590 / 13070 | 5 / 13070 | 39,703 / 52,743 |
| directa sin origen | cellTemperature@1.1 | 6339 / 13085 | 1816 / 13085 | 47,021 / 34,664 |
| directa sin origen | cellTemperature@1.15 | 6849 / 13085 | 1946 / 13085 | 69,742 / 50,876 |
| directa sin origen | grid@0.7 | 3993 / 11825 | 3334 / 11825 | 93,606 / 109,755 |
| directa sin origen | grid@0.8 | 5044 / 11825 | 4563 / 11825 | 55,239 / 64,144 |
| directa con origen | Infecar.radiation@1.2 | 1378 / 13070 | 20 / 13070 | 19,746 / 16,102 |
| directa con origen | Infecar.radiation@1.3 | 1507 / 13070 | 64 / 13070 | 28,230 / 23,029 |
| directa con origen | cellTemperature@1.1 | 4605 / 13085 | 807 / 13085 | 27,844 / 30,069 |
| directa con origen | cellTemperature@1.15 | 5346 / 13085 | 861 / 13085 | 41,122 / 44,107 |
| directa con origen | grid@0.7 | 5315 / 11825 | 5121 / 11825 | 61,073 / 67,967 |
| directa con origen | grid@0.8 | 6099 / 11825 | 5991 / 11825 | 36,787 / 40,596 |

Las cifras entre corchetes son intervalos percentiles corregidos dentro de la familia principal del caso. Los resultados por regla, incluidos sus denominadores y las magnitudes de respuesta, están en [metricas.json](metricas.json).
