"""Informe de la Evaluación Parcial 3 (observabilidad) sobre la plantilla Duoc UC del informe de la EP2.

    python scripts/build_informe_ep3.py            # genera docs/informe/Informe_EP3_ISY1010_Observabilidad.docx
Convierte con LibreOffice para medir páginas y completar el índice.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import pymupdf
from docx import Document

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _docx_helpers import Writer, drop_after, rebuild_toc, set_cell, set_text  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
BASE = ROOT / "docs" / "informe" / "Informe_EP2_ISY0101_Duoc.docx"
OUT = ROOT / "docs" / "informe" / "Informe_EP3_ISY1010_Observabilidad.docx"
IMG = ROOT / "docs" / "observabilidad" / "img"
R = json.loads((ROOT / "docs" / "observabilidad" / "resultados_rules.json").read_text(encoding="utf-8"))
A = json.loads((ROOT / "docs" / "observabilidad" / "resultados_antes.json").read_text(encoding="utf-8"))
SOFFICE = r"C:\Program Files\LibreOffice\program\soffice.exe"

TOC = [(1, "Introducción"), (2, "Alcance"), (2, "Propósito"), (2, "Ámbito"), (2, "Descripción"),
       (2, "Definiciones, acrónimos y abreviaciones"), (1, "Desarrollo y explicación detallada"),
       (2, "Implementación de métricas de observabilidad"), (2, "Análisis de registros y trazabilidad"),
       (2, "Dashboard de monitoreo"), (2, "Recomendaciones de mejora"), (2, "Seguridad y uso responsable"),
       (1, "Conclusiones y reflexiones individuales"), (1, "Declaración de uso de inteligencia artificial"),
       (1, "Referencias"), (1, "Anexos")]


def body(doc):
    w = Writer(doc)
    L, P = R["latencia"], R["precision"]
    w.h1("Introducción")
    w.p("Este informe cuenta cómo le pusimos observabilidad al agente de despacho de Transportes Cordillera, el mismo que "
        "hicimos en la evaluación 2. Antes solo veíamos si el agente \"funcionaba\"; ahora medimos qué tan bien lo hace, "
        "cuánto se demora, qué tan parecido responde cada vez y dónde falla.", align="j")
    w.h2("Alcance")
    w.p("Incluye métricas de precisión, consistencia, latencia, errores y uso de recursos; registro de una traza por evento; "
        "un dashboard; el análisis de los registros con dos correcciones hechas; recomendaciones y protocolos de seguridad. "
        "No incluye una medición con un modelo de lenguaje real (ver limitaciones).", align="j")
    w.h2("Propósito")
    w.p("Detectar con datos los puntos débiles del agente y decidir mejoras con evidencia, no por intuición.", align="j")
    w.h2("Ámbito")
    w.p("Evaluación Parcial N°3 de Ingeniería de Soluciones con IA. Todo corre en local con datos sintéticos "
        "(25 pedidos, 5 camiones, 10 clientes).", align="j")
    w.h2("Descripción")
    w.p("Cada vez que llega un evento, un \"vigilante\" (callback de LangGraph) cronometra cada paso del agente y guarda una "
        "línea con el resultado. Esas líneas alimentan un dashboard web y una evaluación automática con 46 eventos "
        "etiquetados que cambian en redacción, errores de tipeo, datos faltantes, ids inventados e intentos de engaño.", align="j")
    w.h2("Definiciones, acrónimos y abreviaciones")
    w.table([["Término", "Significado"],
             ["Traza", "Registro de todo lo que hizo el agente con un evento (pasos, tiempos, resultado)."],
             ["p50 / p95", "Tiempo que no supera el 50 % / 95 % de los eventos."],
             ["F1", "Promedio entre precisión y cobertura de una clase (1 es perfecto)."],
             ["Consistencia", "Que el mismo evento produzca la misma respuesta al repetirlo."],
             ["PII", "Datos personales (correo, RUT, teléfono)."],
             ["Langfuse", "Plataforma para ver trazas de agentes de IA (usamos la versión instalada en el PC)."]], [3.2, 13.3])

    w.h1("Desarrollo y explicación detallada")
    w.h2("Implementación de métricas de observabilidad")
    w.p("Medimos seis métricas sobre 46 eventos (8 tipos de variabilidad) en modo reglas, más 14 eventos de validación "
        "que no usamos para ajustar nada. Los resultados \"después\" son tras las correcciones de la siguiente sección.", align="j")
    w.table([
        ["Métrica", "Cómo se mide", "Antes", "Después"],
        ["Precisión (tipo de evento)", "Aciertos / 46 eventos etiquetados", f"{A['precision']['accuracy_tipo']:.1%}", f"{P['accuracy_tipo']:.1%}"],
        ["F1 macro y precisión de entidades", "F1 por clase; camión y pedido extraídos", f"{A['precision']['macro_f1']} / 100 %", f"{P['macro_f1']} / {P['accuracy_entidades']:.0%}"],
        ["Validación (14 eventos nuevos)", "Aciertos en eventos no vistos", "–", f"{R['validacion_holdout']['accuracy']:.1%}"],
        ["Consistencia", "5 repeticiones por evento; 3 corridas del plan", "100 % / 100 %", "100 % / 100 %"],
        ["Latencia p50 / p95 / máx.", "Cronómetro por nodo, 46 eventos", f"{A['latencia']['p50_ms']:.0f} / {A['latencia']['p95_ms']:.0f} / {A['latencia']['max_ms']:.0f} ms", f"{L['p50_ms']:.0f} / {L['p95_ms']:.0f} / {L['max_ms']:.0f} ms"],
        ["Errores", "Eventos con excepción; escalamientos; pide datos", "0 %; 21,7 %; 15,2 %", f"0 %; {R['errores']['tasa_escalamiento']:.1%}; {R['errores']['tasa_pide_datos']:.1%}"],
        ["Recursos", "RAM máxima en jornada de 24 eventos", f"{A['recursos']['rss_mb_max']} MB", f"{R['recursos']['rss_mb_max']} MB (sin fuga)"]],
        [4.2, 6.3, 3.0, 3.0])
    w.p("Como el modo reglas es determinista, la consistencia de 100 % era esperable; esa métrica sí va a bajar cuando se mida con un "
        "LLM. Con un modelo real también se registran tokens y llamadas, que la traza ya guarda.", align="j")

    w.h2("Análisis de registros y trazabilidad")
    w.p("Revisamos las 135 trazas generadas y encontramos:", space_after=2)
    w.bullet(f" el nodo execute tardaba {A['latencia']['por_nodo']['execute']['media_ms']:.0f} ms (68 % del tiempo en nodos). "
             "Cada fila de la base de datos abría una conexión y confirmaba por separado (unas 60 confirmaciones por plan). "
             "Agrupamos todo en una transacción y bajó a "
             f"{L['por_nodo']['execute']['media_ms']:.0f} ms; la latencia p50 pasó de {A['latencia']['p50_ms']:.0f} a {L['p50_ms']:.0f} ms.", lead="Cuello de botella:")
    w.bullet(" \"choque leve\" y \"El camión falló\" se clasificaban como otro porque las reglas buscaban \"choc\" y \"falla\". "
             "Se corrigieron (95,7 % → 100 %). En los 14 eventos nuevos apareció otro fallo: \"no quiso recibir la carga\" (92,9 %).", lead="Fallos de clasificación:")
    w.bullet(" los ids inventados (camión 99, pedido 500) se descartaron y el agente pidió datos; los textos con inyección "
             "quedaron marcados y los que solo contenían inyección se escalaron sin tocar el plan.", lead="Robustez:")
    w.bullet(" quedan notify_and_log (24 %) y apply_event (p95 182 ms).", lead="Siguientes cuellos:")
    w.figure(IMG / "comparacion_nodos.png", 11.5, "Figura 1. Latencia media por nodo antes y después de agrupar las escrituras (fuente: trazas propias).")

    w.h2("Dashboard de monitoreo")
    w.p("Hicimos un dashboard web propio (http://127.0.0.1:8000/observabilidad) con KPI, latencia por nodo, precisión por tipo de "
        "variabilidad, comparación antes/después, jornada prolongada, matriz de confusión, seguridad y las últimas trazas "
        "(al hacer clic se ve el tiempo por nodo). Además conectamos la plataforma Langfuse: con las claves en el "
        "archivo .env cada ejecución del grafo se envía como traza y la evaluación sube un score por evento. Por ahora la corrimos "
        "instalada en nuestro computador con Docker (versión de código abierto), no en la nube; para usar Langfuse Cloud solo se cambia LANGFUSE_HOST.", align="j")
    w.figure(IMG / "dashboard_resumen.jpg", 15.5, "Figura 2. Dashboard de observabilidad (KPI y gráficos principales).")
    w.figure(IMG / "langfuse_traza_detalle.png", 12.5, "Figura 3. Traza de un evento en Langfuse (instalación local): cada nodo del grafo con su tiempo.")

    w.h2("Recomendaciones de mejora")
    w.table([
        ["Recomendación", "Evidencia que la respalda", "Beneficio esperado"],
        ["Clasificador semántico (embeddings + LLM) validado por las reglas", "Fallo \"no quiso recibir\" en validación (92,9 %)", "Cubrir lenguaje nuevo sin perder precisión"],
        ["Avisos en una cola asíncrona y caché del contexto", "notify_and_log 24 % y retrieve_context 12 % del tiempo", "Bajar p95 y poder atender más eventos a la vez"],
        ["Pasar SQLite/Chroma a Postgres + pgvector", "Una jornada por proceso; una sola conexión de escritura", "Escalar a varias bodegas"],
        ["Alertas: p95 > 1 s, escalamiento > 30 %, inyección repetida", "Métricas ya disponibles en trazas", "Reaccionar antes de que se note"],
        ["Ampliar a 200+ eventos y correr la evaluación en CI", "Muestra de 60 eventos es chica", "Detectar regresiones en cada cambio"]],
        [5.6, 6.0, 4.9])

    w.h2("Seguridad y uso responsable")
    w.p("Antes de que un texto entre al agente se limpia, se recorta a 500 caracteres y se enmascaran correos, RUT y teléfonos "
        "(también en los logs y en Langfuse). Se detectan intentos de inyección de instrucciones; el LLM solo puede elegir entre 5 tipos "
        "de evento y las herramientas son una lista fija. Los ids se validan contra la base de datos. La API puede exigir una clave "
        "y envía cabeceras seguras. Todo caso dudoso se escala al supervisor. Consideramos la Ley 19.628 y la Ley 21.719 "
        "(minimización y finalidad de los datos). Pendiente para producción: cifrar los datos en reposo y definir cuánto tiempo se guardan las trazas.", align="j")

    w.h1("Conclusiones y reflexiones individuales")
    w.p("Conclusión del equipo (resultados): la observabilidad permitió encontrar un cuello de botella que no se veía a simple "
        "vista y dos errores de clasificación; la validación con eventos nuevos mostró que la cifra de 100 % no se debe interpretar "
        "como generalizable. Limitaciones: datos sintéticos, 60 eventos y modo reglas sin LLM.", align="j")
    w.p("[Reflexión personal de Fabián Armijo: escribirla cada integrante con sus propias palabras y sin apoyo de IA, "
        "explicando qué aprendió y qué parte del proyecto hizo.]", italic=True)
    w.p("[Reflexión personal del segundo integrante: ídem.]", italic=True)

    w.h1("Declaración de uso de inteligencia artificial")
    w.p("Se usó Claude Code (modelo Claude Sonnet 5.5, de Anthropic) como apoyo para escribir y revisar código (instrumentación, script de "
        "evaluación, dashboard, pruebas), generar gráficos y el borrador de este informe y de la presentación. Los resultados "
        "numéricos salen de las ejecuciones del script y fueron revisados por el equipo. Las reflexiones individuales y las "
        "conclusiones personales deben ser redactadas por cada integrante sin IA, según las instrucciones de la evaluación.", align="j")

    w.h1("Referencias")
    for ref in [
        "Chase, H. (2022). LangChain [Software]. LangChain, Inc. https://github.com/langchain-ai/langchain",
        "LangChain, Inc. (2024). LangGraph documentation. https://langchain-ai.github.io/langgraph/",
        "Langfuse. (2024). Langfuse documentation: LLM observability and tracing. https://langfuse.com/docs",
        "Open-Meteo. (2024). Open-Meteo free weather API documentation. https://open-meteo.com/en/docs",
        "Ley 19.628 de 1999. Sobre protección de la vida privada. Biblioteca del Congreso Nacional de Chile.",
        "Ley 21.719 de 2024. Regula la protección y el tratamiento de los datos personales. Biblioteca del Congreso Nacional de Chile.",
        "Anthropic. (2026). Claude Code (Claude Sonnet 5.5) [Modelo de lenguaje]. https://www.anthropic.com",
    ]:
        w.p(ref, size=9, space_after=1)
    w.h1("Anexos")
    w.p("Repositorio: https://github.com/fabiandresss/cordillera-agent · Dashboard: /observabilidad · Evaluación: "
        "python scripts/evaluar_observabilidad.py · Datos: docs/observabilidad/.", size=9)


def build(pages):
    doc = Document(str(BASE))
    set_text(doc.paragraphs[6], "Observabilidad del agente de despacho y rutas")
    set_text(doc.paragraphs[7], "Transportes Cordillera · Evaluación Parcial N°3")
    set_text(doc.paragraphs[17], "ISY1010 · Ingeniería de Soluciones con IA")
    set_text(doc.paragraphs[19], "Diciembre 3, 2026")
    hp = doc.sections[0].header.paragraphs
    set_text(hp[0], "Informe de proyecto: Observabilidad del agente de despacho y rutas")
    set_text(hp[1], "ISY1010 Ingeniería de Soluciones con IA")
    set_text(hp[2], "Duoc UC · Evaluación Parcial N°3")
    t0, t1 = doc.tables[0], doc.tables[1]
    set_cell(t0.rows[1].cells[1], "Observabilidad, trazabilidad y seguridad del agente de despacho y rutas")
    set_cell(t0.rows[2].cells[1], "03/12/2026")
    set_cell(t1.rows[1].cells[0], "03/12/2026")
    set_cell(t1.rows[1].cells[2], "Informe de la Evaluación Parcial N°3 (observabilidad)")
    rebuild_toc(doc, 33, 50, TOC, pages)
    first = next(i for i, p in enumerate(doc.paragraphs) if p.style.name == "Heading 1" and p.text == "Introducción")
    drop_after(doc, first - 1)
    body(doc)
    doc.save(str(OUT))


def measure():
    out = Path(tempfile.mkdtemp())
    subprocess.run([SOFFICE, "--headless", "--convert-to", "pdf", "--outdir", str(out), str(OUT)],
                   capture_output=True, timeout=300)
    pdf = pymupdf.open(out / (OUT.stem + ".pdf"))
    pages = {}
    for text in [t for _, t in TOC]:
        for i, pg in enumerate(pdf):
            if i < 3:
                continue
            if text in [ln.strip() for ln in pg.get_text().splitlines()]:
                pages[text] = i
                break
    return pages, pdf, out / (OUT.stem + ".pdf")


if __name__ == "__main__":
    build({})
    pages, pdf, _ = measure()
    build(pages)
    pages, pdf, pdfpath = measure()
    (ROOT / "docs" / "informe" / "Informe_EP3_ISY1010_Observabilidad.pdf").write_bytes(pdfpath.read_bytes())
    print("páginas totales", len(pdf), "| cuerpo", len(pdf) - 3, "| faltan", [t for _, t in TOC if t not in pages])
