# Experimento de predicción frente a persistencia

Los contrastes se expresan como reducción del MAE. Un valor positivo favorece al modelo mencionado primero en la columna. S y M son la misma arquitectura sin y con penalización metamórfica. Las comparaciones principales usan TabNet en Europlátano y KAN en Infecar. Las ventanas de ambos casos ya se habían evaluado y sus resultados son exploratorios.

En **Europlátano**, la M con menor MAE observado fue **pérdida absoluta** (438,783 kg, frente a 511,025 kg de persistencia). Su par S obtuvo 438,021 kg. La ganancia de M frente a S fue -0,761 [-5,429 a 3,206] kg y las tasas de fallo fueron 43,851 % en S y 40,889 % en M. Los intervalos corregidos favorecieron a M frente a persistencia en pérdida absoluta, reglas revisadas. En esas variantes, la combinación de menor MAE frente a S y menos fallos no quedó acreditada.

En **Infecar**, la M con menor MAE observado fue **reglas revisadas** (442,557 Wh, frente a 487,857 Wh de persistencia). Su par S obtuvo 442,415 Wh. La ganancia de M frente a S fue -0,142 [-7,207 a 7,491] Wh y las tasas de fallo fueron 45,015 % en S y 0,000 % en M. Al reunir todas las horas, ningún contraste corregido mostró una reducción del MAE frente a persistencia.

En las 1167 horas diurnas de Infecar, esa variante M obtuvo 958,543 Wh, su par S obtuvo 957,357 Wh y la persistencia obtuvo 1079,644 Wh. La ganancia frente a persistencia fue 121,101 [15,552 a 237,087] Wh.

Al aumentar la radiación prevista, M redujo su pronóstico en 803 de 16650 comprobaciones. Los incumplimientos se cuentan cuando el descenso supera la tolerancia por ventana.

## 1. Predicción directa con el valor de origen

**Europlátano** · MAE en kg

| Variante | MAE S | MAE M | MAE persistencia | M frente a S | M frente a persistencia | M frente al control | Fallos S / M (%) |
|---|---:|---:|---:|---:|---:|---:|---:|
| directa sin origen | 554,006 | 571,995 | 511,025 | -17,989 [-32,731 a -6,039] | -60,970 [-79,289 a -40,718] | — | 42,358 / 33,081 |
| directa con origen | 478,662 | 514,407 | 511,025 | -35,744 [-45,358 a -26,614] | -3,381 [-18,727 a 13,976] | 57,588 [43,968 a 68,972] | 42,972 / 32,814 |

**Infecar** · MAE en Wh

| Variante | MAE S | MAE M | MAE persistencia | M frente a S | M frente a persistencia | M frente al control | Fallos S / M (%) |
|---|---:|---:|---:|---:|---:|---:|---:|
| directa sin origen | 517,803 | 514,300 | 487,857 | 3,502 [-6,311 a 14,293] | -26,443 [-92,712 a 35,987] | — | 30,702 / 15,358 |
| directa con origen | 485,262 | 480,402 | 487,857 | 4,860 [-3,858 a 14,441] | 7,455 [-40,612 a 53,780] | 33,898 [8,378 a 62,978] | 31,925 / 16,935 |

## 2. Corrección de persistencia

**Europlátano** · MAE en kg

| Variante | MAE S | MAE M | MAE persistencia | M frente a S | M frente a persistencia | M frente al control | Fallos S / M (%) |
|---|---:|---:|---:|---:|---:|---:|---:|
| corrección residual | 481,968 | 506,426 | 511,025 | -24,459 [-32,260 a -14,935] | 4,599 [-8,400 a 18,938] | 7,980 [0,108 a 18,370] | 39,614 / 27,595 |

**Infecar** · MAE en Wh

| Variante | MAE S | MAE M | MAE persistencia | M frente a S | M frente a persistencia | M frente al control | Fallos S / M (%) |
|---|---:|---:|---:|---:|---:|---:|---:|
| corrección residual | 469,313 | 466,213 | 487,857 | 3,100 [-11,490 a 17,559] | 21,644 [-28,881 a 70,847] | 14,189 [-28,239 a 57,010] | 43,343 / 29,796 |

## 3. Historial reciente

**Europlátano** · MAE en kg

| Variante | MAE S | MAE M | MAE persistencia | M frente a S | M frente a persistencia | M frente al control | Fallos S / M (%) |
|---|---:|---:|---:|---:|---:|---:|---:|
| historial reciente | 465,770 | 497,516 | 511,025 | -31,746 [-41,325 a -22,680] | 13,509 [-1,277 a 28,665] | 8,910 [0,762 a 16,742] | 40,023 / 25,863 |

**Infecar** · MAE en Wh

| Variante | MAE S | MAE M | MAE persistencia | M frente a S | M frente a persistencia | M frente al control | Fallos S / M (%) |
|---|---:|---:|---:|---:|---:|---:|---:|
| historial reciente | 443,559 | 445,678 | 487,857 | -2,119 [-13,320 a 7,385] | 42,179 [-10,611 a 99,635] | 20,535 [-17,299 a 50,468] | 42,276 / 30,128 |

## 4. Función de pérdida

**Europlátano** · MAE en kg

| Variante | MAE S | MAE M | MAE persistencia | M frente a S | M frente a persistencia | M frente al control | Fallos S / M (%) |
|---|---:|---:|---:|---:|---:|---:|---:|
| pérdida absoluta | 438,021 | 438,783 | 511,025 | -0,761 [-5,429 a 3,206] | 72,243 [59,006 a 85,546] | 58,734 [52,674 a 65,407] | 43,851 / 40,889 |
| pérdida Huber | 443,339 | 561,719 | 511,025 | -118,380 [-139,327 a -101,498] | -50,694 [-73,418 a -31,735] | -64,203 [-87,524 a -44,854] | 42,780 / 22,387 |

**Infecar** · MAE en Wh

| Variante | MAE S | MAE M | MAE persistencia | M frente a S | M frente a persistencia | M frente al control | Fallos S / M (%) |
|---|---:|---:|---:|---:|---:|---:|---:|
| pérdida absoluta | 450,444 | 451,308 | 487,857 | -0,864 [-6,407 a 4,252] | 36,549 [-3,809 a 79,215] | -5,630 [-25,887 a 16,950] | 41,062 / 33,270 |
| pérdida Huber | 450,396 | 451,117 | 487,857 | -0,721 [-12,143 a 10,087] | 36,741 [-5,601 a 82,506] | -5,438 [-25,224 a 15,376] | 42,292 / 30,889 |

## 5. Previsión meteorológica local

**Infecar** · MAE en Wh

| Variante | MAE S | MAE M | MAE persistencia | M frente a S | M frente a persistencia | M frente al control | Fallos S / M (%) |
|---|---:|---:|---:|---:|---:|---:|---:|
| historial meteorológico | 442,707 | 446,943 | 487,857 | -4,236 [-15,421 a 6,615] | 40,914 [-11,816 a 98,522] | -1,265 [-11,083 a 9,591] | 42,177 / 30,649 |
| previsión meteorológica | 442,415 | 445,824 | 487,857 | -3,409 [-17,491 a 8,930] | 42,034 [-9,264 a 95,893] | 1,119 [-13,775 a 13,308] | 42,000 / 30,363 |

## 6. Relaciones revisadas

**Europlátano** · MAE en kg

| Variante | MAE S | MAE M | MAE persistencia | M frente a S | M frente a persistencia | M frente al control | Fallos S / M (%) |
|---|---:|---:|---:|---:|---:|---:|---:|
| reglas revisadas | 465,770 | 477,377 | 511,025 | -11,607 [-21,604 a -0,761] | 33,648 [20,555 a 49,379] | 20,139 [9,084 a 32,854] | 36,181 / 22,810 |

**Infecar** · MAE en Wh

| Variante | MAE S | MAE M | MAE persistencia | M frente a S | M frente a persistencia | M frente al control | Fallos S / M (%) |
|---|---:|---:|---:|---:|---:|---:|---:|
| reglas revisadas | 442,415 | 442,557 | 487,857 | -0,142 [-7,207 a 7,491] | 45,301 [-3,319 a 97,789] | 3,267 [-7,677 a 14,215] | 45,015 / 0,000 |

## Selección por validación y reserva de Europlátano

En Europlátano, **pérdida absoluta** superó el criterio en 4 ventanas de validación. Se ejecutó también con KAN.

En la segunda arquitectura, el MAE fue 438,620 kg para S, 532,435 kg para M y 511,025 kg para persistencia. La ganancia de M fue -93,816 [-105,592 a -80,852] kg frente a S y -21,410 [-30,328 a -13,392] kg frente a persistencia. Las tasas de fallo fueron 42,429 % en S y 31,178 % en M.

En Infecar, **reglas revisadas** superó el criterio en 3 ventanas de validación. Se ejecutó también con TabNet.

En la segunda arquitectura, el MAE fue 484,369 Wh para S, 478,718 Wh para M y 487,857 Wh para persistencia. La ganancia de M fue 5,651 [-8,183 a 20,253] Wh frente a S y 9,139 [-41,464 a 51,148] Wh frente a persistencia. Las tasas de fallo fueron 36,150 % en S y 20,228 % en M.

La reserva contiene 38 fechas con objetivos en enero y febrero de 2026. La auditoría local encontró recuentos de esa cola en el diseño original, sin localizar puntuaciones previas de esas fechas. Se fijaron las variantes antes de puntuar. Es una comprobación temporal corta, con pocas fechas efectivas para el remuestreo.

| Modelo | MAE (kg) |
|---|---:|
| pérdida absoluta (M) | 483,329 |
| pérdida absoluta (S) | 478,086 |
| pérdida absoluta (lineal) | 483,413 |
| Persistencia | 533,629 |
| corrección residual (M) | 536,405 |
| corrección residual (S) | 511,709 |
| corrección residual (lineal) | 521,495 |

| Contraste | Ganancia con bloques de 7 días | Ganancia con bloques de 14 días |
|---|---:|---:|
| pérdida absoluta · M frente a S | -5,243 [-19,032 a 3,880] | -5,243 [-20,233 a 4,560] |
| pérdida absoluta · M frente a persistencia | 50,301 [6,194 a 90,094] | 50,301 [-1,362 a 92,734] |
| pérdida absoluta · S frente a persistencia | 55,543 [10,892 a 96,708] | 55,543 [2,218 a 101,034] |
| pérdida absoluta · M frente a corrección lineal | 0,085 [-29,838 a 33,547] | 0,085 [-32,056 a 26,585] |
| corrección residual · M frente a S | -24,696 [-51,676 a 4,166] | -24,696 [-55,435 a 3,968] |
| corrección residual · M frente a persistencia | -2,776 [-42,437 a 32,469] | -2,776 [-43,265 a 30,182] |
| corrección residual · S frente a persistencia | 21,920 [-13,746 a 52,865] | 21,920 [-18,069 a 53,120] |
| corrección residual · M frente a corrección lineal | -14,910 [-39,387 a 20,124] | -14,910 [-37,344 a 14,725] |

Las diferencias por fecha están en [metricas.json](metricas.json).

## Lectura de la evidencia

Los intervalos usan 20.000 remuestreos emparejados de semillas y bloques por fecha objetivo. La corrección de Bonferroni da una cobertura simultánea nominal del 95 % dentro de cada familia de contrastes. Los bloques principales son de 56 días en Europlátano y de siete en Infecar. Los resultados agregados dan el mismo peso a cada año en Europlátano y a cada fila en Infecar. El agregado diurno de Infecar usa la elevación solar en el centro de la hora objetivo. Cada comprobación cuenta una fila elegible, una magnitud y una semilla. Menos incumplimientos significan mayor conformidad con las relaciones ensayadas. La comparación de MAE frente a S determina si la penalización añade precisión dentro de la arquitectura estudiada.

Se verificaron 760 checkpoints y se reconstruyó una muestra de predicciones. Los pesos de las penalizaciones conservaron su valor nominal al cambiar la pérdida, lo que puede cambiar su influencia relativa. Para la regla de superficie, el denominador de la pérdida relativa se acotó usando el rango intercuartílico de entrenamiento. La evaluación de incumplimientos conservó la tolerancia por ventana. La disponibilidad efectiva de las mediciones de origen permanece condicionada a lo que permiten documentar los archivos.

Las previsiones meteorológicas se construyeron con observaciones locales previas. Sus resultados están en [meteorología](ablation-05/meteorologia.json).

[Métricas completas](metricas.json) · [Selección](seleccion-validacion.json) · [Verificación](verificacion.json)
