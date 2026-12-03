"""Write comparison reports from the archived outcomes."""
from pathlib import Path
import json

from analysis import REPORTS
from experiment import PRIMARY, spec_for, variants


TITLES = {
    1: "Predicción directa con el valor de origen",
    2: "Corrección de persistencia",
    3: "Historial reciente",
    4: "Función de pérdida",
    5: "Previsión meteorológica local",
    6: "Relaciones revisadas",
}
LABELS = {"europlatano":"Europlátano", "energigran":"Infecar"}
ARCHITECTURES = {"tabnet": "TabNet", "kan": "KAN"}
VARIANT_LABELS = {
    "directa_sin_origen": "directa sin origen",
    "directa_con_origen": "directa con origen",
    "residual": "corrección residual",
    "historia": "historial reciente",
    "perdida_mae": "pérdida absoluta",
    "perdida_huber": "pérdida Huber",
    "historia_meteo": "historial meteorológico",
    "prevision_meteo": "previsión meteorológica",
    "reglas_revisadas": "reglas revisadas",
}


def fmt(x):
    return "—" if x is None else f"{x:.3f}".replace(".",",")


def useful(data, label):
    interval = data["contrastes"].get(label, {}).get("ic")
    return interval is not None and interval[0] > 0


def display(c):
    return f"{fmt(c['ganancia_mae'])} [{fmt(c['ic'][0])} a {fmt(c['ic'][1])}]" if c["ic"] else fmt(c["ganancia_mae"])


def failure_rate(metrics, name, arm, suite):
    rules = metrics["reglas"].get(f"{name}/{arm}",{})
    eligible = sum(r["elegibles"] for k,r in rules.items() if k.startswith(suite+"/"))
    fails = sum(r["fallos"] for k,r in rules.items() if k.startswith(suite+"/"))
    return float(100*fails/eligible) if eligible else None


def rule_table(case, data, names):
    rows = ["| Variante | Regla | Fallos S / evaluaciones | Fallos M / evaluaciones | Cambio absoluto medio S / M |",
            "|---|---|---:|---:|---:|"]
    for name in names:
        spec = spec_for(case, name)
        suite = "revisada" if spec.aligned else "original"
        supervisor = spec.parent if spec.aligned else name
        d_s = data["reglas"][f"{supervisor}/S"]
        d_m = data["reglas"][f"{name}/M"]
        for rule, m in d_m.items():
            if not rule.startswith(suite+"/"):
                continue
            s = d_s[rule]
            rows.append(f"| {VARIANT_LABELS[name]} | {rule.split('/', 1)[1]} | "
                        f"{s['fallos']} / {s['elegibles']} | {m['fallos']} / {m['elegibles']} | "
                        f"{fmt(s['media_cambio_absoluto'])} / {fmt(m['media_cambio_absoluto'])} |")
    return rows


def pilot_table(case, data, pilot):
    rows = [
        "| Variante | MAE S | MAE M | MAE persistencia | M frente a S | M frente a persistencia | M frente al control | Fallos S / M (%) |",
        "|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    scores = data["mae_r2"]
    contrasts = data["contrastes"]
    for name in variants(case):
        spec = spec_for(case,name)
        if spec.pilot != pilot:
            continue
        supervisor = spec.parent if spec.aligned else name
        s,m,p = (scores[k]["MAE"] for k in (f"{supervisor}/S",f"{name}/M","persistencia/P"))
        suffix = "revisada" if spec.aligned else "original"
        a,b = failure_rate(data,supervisor,"S",suffix), failure_rate(data,name,"M",suffix)
        desc = [display(contrasts[label]) if label in contrasts else "—" for label in (
                f"{name}: M frente a S", f"{name}: M frente a persistencia", f"{name}: M frente a control M")]
        rows.append(f"| {VARIANT_LABELS[name]} | {fmt(s)} | {fmt(m)} | {fmt(p)} | "
                    f"{' | '.join(desc)} | {fmt(a)} / {fmt(b)} |")
    return rows


def render():
    metrics = json.loads((REPORTS/"metricas.json").read_text())
    selection = json.loads((REPORTS/"seleccion-validacion.json").read_text())
    verification = json.loads((REPORTS/"verificacion.json").read_text())
    lines = ["# Experimento de predicción frente a persistencia","",
             "Los contrastes se expresan como reducción del MAE. Un valor positivo favorece al modelo mencionado primero en la columna. "
             "S y M son la misma arquitectura sin y con penalización metamórfica. Las comparaciones principales usan TabNet "
             "en Europlátano y KAN en Infecar. Las ventanas de ambos casos ya se habían evaluado y sus resultados son exploratorios.",""]
    pending = any(info["candidato"] and "segunda_arquitectura" not in metrics[case] for case, info in selection.items())
    if pending:
        lines += ["**Resultados de las arquitecturas principales y de la reserva.** La evaluación en las segundas arquitecturas sigue en curso.", ""]
    for case in selection:
        data = metrics[case]
        best = min((v["MAE"], k) for k,v in data["mae_r2"].items() if k.endswith("/M"))
        wins = []
        for name in variants(case):
            if useful(data,f"{name}: M frente a persistencia"):
                wins.append(VARIANT_LABELS[name])
        name_best = best[1].split("/")[0]
        spec_best = spec_for(case, name_best)
        supervisor = spec_best.parent if spec_best.aligned else name_best
        unit = "kg" if case == "europlatano" else "Wh"
        label = VARIANT_LABELS[name_best]
        contrast = data["contrastes"][f"{name_best}: M frente a S"]
        suite = "revisada" if spec_best.aligned else "original"
        s, m = (failure_rate(data, name, arm, suite) for name, arm in ((supervisor,"S"),(name_best,"M")))
        row = (f"En **{LABELS[case]}**, la M con menor MAE observado fue **{label}** "
               f"({fmt(best[0])} {unit}, frente a {fmt(data['mae_r2']['persistencia/P']['MAE'])} {unit} de persistencia). "
               f"Su par S obtuvo {fmt(data['mae_r2'][f'{supervisor}/S']['MAE'])} {unit}. La ganancia de M "
               f"frente a S fue {display(contrast)} {unit} y las tasas de fallo fueron {fmt(s)} % en S y {fmt(m)} % en M. ")
        if wins:
            row += "Los intervalos corregidos favorecieron a M frente a persistencia en " + ", ".join(wins) + "."
        else:
            scope = "Al reunir todas las horas, " if case == "energigran" else "En el agregado de los cuatro años, "
            row += scope + "ningún contraste corregido mostró una reducción del MAE frente a persistencia."
        strict = []
        for name in variants(case):
            spec = spec_for(case, name)
            parent = spec.parent if spec.aligned else name
            suite = "revisada" if spec.aligned else "original"
            s,m = failure_rate(data,parent,"S",suite), failure_rate(data,name,"M",suite)
            if useful(data,f"{name}: M frente a persistencia") and useful(data,f"{name}: M frente a S") and s is not None and m is not None and m < s:
                strict.append(VARIANT_LABELS[name])
        if strict:
            row += " También se redujo el MAE frente a S y hubo menos fallos en " + ", ".join(strict) + "."
        elif wins:
            row += " En esas variantes, la combinación de menor MAE frente a S y menos fallos no quedó acreditada."
        lines += [row,""]
        if case == "energigran" and data["diurno"]:
            day = data["diurno"]
            key = f"{name_best}: M frente a persistencia"
            lines += [f"En las {day['persistencia/P']['n']} horas diurnas de Infecar, esa variante M obtuvo "
                      f"{fmt(day[best[1]]['MAE'])} Wh, su par S obtuvo {fmt(day[f'{supervisor}/S']['MAE'])} Wh "
                      f"y la persistencia obtuvo {fmt(day['persistencia/P']['MAE'])} Wh. "
                      f"La ganancia frente a persistencia fue {display(data['contrastes_diurnos'][key])} Wh.", ""]
            revised = [r for name, r in data["reglas"]["reglas_revisadas/M"].items() if name.startswith("revisada/")]
            if revised and all("descensos" in r for r in revised):
                n_decreases = sum(r["descensos"] for r in revised)
                n_checked = sum(r["elegibles"] for r in revised)
                lines += [f"Al aumentar la radiación prevista, M redujo su pronóstico en {n_decreases} de "
                          f"{n_checked} comprobaciones. Los incumplimientos se cuentan cuando el descenso supera la tolerancia por ventana.", ""]
    for pilot,title in TITLES.items():
        if not (REPORTS/f"ablation-{pilot:02}").exists():
            continue
        lines += [f"## {pilot}. {title}",""]
        page = [f"# {title}",""]
        for case in selection:
            names = [name for name in variants(case) if spec_for(case,name).pilot==pilot]
            if not names:
                continue
            unit = "kg" if case=="europlatano" else "Wh"
            section = [f"**{LABELS[case]}** · MAE en {unit}","",*pilot_table(case,metrics[case],pilot),""]
            lines += section
            page += section
            if case == "energigran":
                day = metrics[case]["diurno"]
                if day:
                    page += ["### Horas diurnas", "", "| Variante | MAE S (Wh) | MAE M (Wh) | MAE persistencia (Wh) |",
                             "|---|---:|---:|---:|"]
                    for name in names:
                        spec = spec_for(case, name)
                        supervisor = spec.parent if spec.aligned else name
                        s,m,p = (fmt(day[k]["MAE"]) for k in (f"{supervisor}/S",f"{name}/M","persistencia/P"))
                        page.append(f"| {VARIANT_LABELS[name]} | {s} | {m} | {p} |")
                    page += [""]
            page += [f"Los cambios absolutos de la predicción se expresan en {unit}.", "",
                     *rule_table(case, metrics[case], names), ""]
            if pilot == 6:
                name = names[0]
                parent = spec_for(case, name).parent
                d_old = metrics[case]["reglas"][f"{parent}/M"]
                d_new = metrics[case]["reglas"][f"{name}/M"]
                page += ["### Comparación de las dos penalizaciones", "",
                         "| Conjunto y regla | Fallos M original / evaluaciones | Fallos M revisada / evaluaciones |",
                         "|---|---:|---:|"]
                for rule, new in d_new.items():
                    old = d_old[rule]
                    page.append(f"| {rule} | {old['fallos']} / {old['elegibles']} | {new['fallos']} / {new['elegibles']} |")
                page.append("")
        page += ["Las cifras entre corchetes son intervalos percentiles corregidos dentro de la familia principal del caso. "
                 "Los resultados por regla, incluidos sus denominadores y las magnitudes de respuesta, están en [metricas.json](metricas.json).",""]
        (REPORTS/f"ablation-{pilot:02}"/"INFORME.md").write_text("\n".join(page))
    lines += ["## Selección por validación y reserva de Europlátano",""]
    for case, info in selection.items():
        choice = info["candidato"]
        if choice:
            second = metrics[case].get("segunda_arquitectura")
            lines += [f"En {LABELS[case]}, **{VARIANT_LABELS[choice]}** superó el criterio en "
                      f"{info['ventanas_superadas'][choice]} ventanas de validación. "
                      f"{'Se ejecutó' if second else 'Se está ejecutando'} también con {ARCHITECTURES[info['segunda_arquitectura']]}.",""]
            if second is None:
                continue
            spec = spec_for(case, choice)
            supervisor = spec.parent if spec.aligned else choice
            unit = "kg" if case == "europlatano" else "Wh"
            s,m,p = (fmt(second["mae_r2"][k]["MAE"]) for k in (f"{supervisor}/S",f"{choice}/M","persistencia/P"))
            delta_s, delta_p = (display(second["contrastes"][f"{choice}: M frente a {ref}"]) for ref in ("S","persistencia"))
            suite = "revisada" if spec.aligned else "original"
            rate_s, rate_m = (fmt(failure_rate(second, name, arm, suite))
                              for name, arm in ((supervisor,"S"),(choice,"M")))
            lines += [f"En la segunda arquitectura, el MAE fue {s} {unit} para S, {m} {unit} para M y {p} {unit} para "
                      f"persistencia. La ganancia de M fue {delta_s} {unit} frente a S y {delta_p} {unit} frente a persistencia. "
                      f"Las tasas de fallo fueron {rate_s} % en S y {rate_m} % en M.",""]
        else:
            lines += [f"En {LABELS[case]}, ninguna variante superó a la vez a su control y a persistencia en al menos tres validaciones.",""]
    if "reserva_2026" in metrics:
        reserve = metrics["reserva_2026"]
        lines += [f"La reserva contiene {reserve['n_fechas']} fechas con objetivos en enero y febrero de 2026. "
                  "La auditoría local encontró recuentos de esa cola en el diseño original, sin localizar puntuaciones previas de esas fechas. "
                  "Se fijaron las variantes antes de puntuar. Es una comprobación temporal corta, con pocas fechas efectivas para el remuestreo.","",
                  "| Modelo | MAE (kg) |", "|---|---:|"]
        for name, score in reserve["mae_r2"].items():
            variant, arm = name.split("/")
            label = "Persistencia" if variant == "persistencia" else f"{VARIANT_LABELS[variant]} ({arm})"
            lines.append(f"| {label} | {fmt(score['MAE'])} |")
        lines += ["", "| Contraste | Ganancia con bloques de 7 días | Ganancia con bloques de 14 días |", "|---|---:|---:|"]
        for name, contrast in reserve["contrastes_7_dias"].items():
            sensitivity = reserve["contrastes_14_dias"][name]
            variant, _, label = name.partition(": ")
            label = label.replace("correccion", "corrección")
            lines.append(f"| {VARIANT_LABELS[variant]} · {label} | {display(contrast)} | {display(sensitivity)} |")
        lines += ["", "Las diferencias por fecha están en [metricas.json](metricas.json)." ]
    lines += ["", "## Lectura de la evidencia","",
              "Los intervalos usan 20.000 remuestreos emparejados de semillas y bloques por fecha objetivo. "
              "La corrección de Bonferroni da una cobertura simultánea nominal del 95 % dentro de cada familia de contrastes. "
              "Los bloques principales son de 56 días en Europlátano y de siete en Infecar. "
              "Los resultados agregados dan el mismo peso a cada año en Europlátano y a cada fila en Infecar. "
              "El agregado diurno de Infecar usa la elevación solar en el centro de la hora objetivo. "
              "Cada comprobación cuenta una fila elegible, una magnitud y una semilla. Menos incumplimientos significan mayor conformidad con las relaciones ensayadas. "
              "La comparación de MAE frente a S determina si la penalización añade precisión dentro de la arquitectura estudiada.","",
              f"Se verificaron {verification['ajustes_clasificados']} checkpoints y se reconstruyó una muestra de predicciones. "
              "Los pesos de las penalizaciones conservaron su valor nominal al cambiar la pérdida, lo que puede cambiar su influencia relativa. "
              "Para la regla de superficie, el denominador de la pérdida relativa se acotó usando el rango intercuartílico de entrenamiento. "
              "La evaluación de incumplimientos conservó la tolerancia por ventana. "
              "La disponibilidad efectiva de las mediciones de origen permanece condicionada a lo que permiten documentar los archivos.", ""]
    if "energigran" in selection:
        lines += ["Las previsiones meteorológicas se construyeron con observaciones locales previas. "
                  "Sus resultados están en [meteorología](ablation-05/meteorologia.json).", ""]
    lines += [
              "[Métricas completas](metricas.json) · [Selección](seleccion-validacion.json) · [Verificación](verificacion.json)",""]
    (REPORTS/"INFORME.md").write_text("\n".join(lines))
    print(f"Informe: {REPORTS/'INFORME.md'}", flush=True)


if __name__=="__main__":
    render()
