# Previsión meteorológica local

**Infecar** · MAE en Wh

| Variante | MAE S | MAE M | MAE persistencia | M frente a S | M frente a persistencia | M frente al control | Fallos S / M (%) |
|---|---:|---:|---:|---:|---:|---:|---:|
| historial meteorológico | 442,707 | 446,943 | 487,857 | -4,236 [-15,421 a 6,615] | 40,914 [-11,816 a 98,522] | -1,265 [-11,083 a 9,591] | 42,177 / 30,649 |
| previsión meteorológica | 442,415 | 445,824 | 487,857 | -3,409 [-17,491 a 8,930] | 42,034 [-9,264 a 95,893] | 1,119 [-13,775 a 13,308] | 42,000 / 30,363 |

### Horas diurnas

| Variante | MAE S (Wh) | MAE M (Wh) | MAE persistencia (Wh) |
|---|---:|---:|---:|
| historial meteorológico | 959,595 | 967,636 | 1079,644 |
| previsión meteorológica | 957,357 | 964,658 | 1079,644 |

Los cambios absolutos de la predicción se expresan en Wh.

| Variante | Regla | Fallos S / evaluaciones | Fallos M / evaluaciones | Cambio absoluto medio S / M |
|---|---|---:|---:|---:|
| historial meteorológico | Infecar.radiation@1.2 | 4050 / 13070 | 0 / 13070 | 34,112 / 4,172 |
| historial meteorológico | Infecar.radiation@1.3 | 4338 / 13070 | 0 / 13070 | 49,708 / 6,117 |
| historial meteorológico | cellTemperature@1.1 | 0 / 13085 | 0 / 13085 | 23,489 / 45,942 |
| historial meteorológico | cellTemperature@1.15 | 0 / 13085 | 0 / 13085 | 35,079 / 68,424 |
| historial meteorológico | grid@0.7 | 11825 / 11825 | 11490 / 11825 | 35,470 / 4,083 |
| historial meteorológico | grid@0.8 | 11825 / 11825 | 11791 / 11825 | 23,397 / 2,585 |
| previsión meteorológica | Infecar.radiation@1.2 | 3965 / 13070 | 0 / 13070 | 30,017 / 4,654 |
| previsión meteorológica | Infecar.radiation@1.3 | 4288 / 13070 | 0 / 13070 | 43,715 / 6,804 |
| previsión meteorológica | cellTemperature@1.1 | 0 / 13085 | 0 / 13085 | 18,519 / 32,898 |
| previsión meteorológica | cellTemperature@1.15 | 0 / 13085 | 0 / 13085 | 27,610 / 48,886 |
| previsión meteorológica | grid@0.7 | 11825 / 11825 | 11297 / 11825 | 33,739 / 5,295 |
| previsión meteorológica | grid@0.8 | 11825 / 11825 | 11767 / 11825 | 22,341 / 3,381 |

Las cifras entre corchetes son intervalos percentiles corregidos dentro de la familia principal del caso. Los resultados por regla, incluidos sus denominadores y las magnitudes de respuesta, están en [metricas.json](metricas.json).
