"""Informe de la Evaluación Final Transversal (PDF) sobre la plantilla Duoc UC de la EP2."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import build_informe_ep3 as ep3  # noqa: E402  (reutiliza medición y portada)
from docx import Document  # noqa: E402
from _docx_helpers import Writer, drop_after, rebuild_toc, set_cell, set_text  # noqa: E402

ROOT = ep3.ROOT
OUT = ROOT / "docs" / "informe" / "Informe_EFT_ISY0101_Cordillera.docx"
IMG = ROOT / "docs" / "observabilidad" / "img"
DIAG = ROOT / "docs" / "diagramas"
R, A = ep3.R, ep3.A
L, P = R["latencia"], R["precision"]

TOC = [(1, "Introducción"), (2, "Alcance"), (2, "Propósito"), (2, "Definiciones, acrónimos y abreviaciones"),
       (1, "1. Análisis del caso organizacional"), (1, "2. Diseño de la solución basada en LLM y RAG"),
       (2, "2.1 Formulación de prompts"), (2, "2.2 Pipeline RAG"), (2, "2.3 Arquitectura"),
       (2, "2.4 Justificación de decisiones"), (1, "3. Desarrollo del agente funcional"),
       (2, "3.1 Herramientas de consulta, escritura y razonamiento"), (2, "3.2 Memoria y recuperación de contexto"),
       (2, "3.3 Planificación y toma de decisiones"), (2, "3.4 Orquestación y flujo de trabajo"),
       (1, "4. Observabilidad, trazabilidad y seguridad"), (2, "4.1 Métricas"), (2, "4.2 Análisis de registros y mejoras"),
       (2, "4.3 Seguridad y uso responsable"), (1, "5. Conclusiones y reflexiones individuales"),
       (1, "Declaración de uso de inteligencia artificial"), (1, "Referencias"), (1, "Anexos")]


def body(doc):
    w = Writer(doc)
    w.h1("Introducción")
    w.p("Este informe es la versión final del proyecto del semestre: un agente de IA que ayuda a una empresa de transporte "
        "ficticia (Transportes Cordillera) a organizar su reparto diario y a replanificar cuando algo sale mal. Seguimos los apartados "
        "pedidos en la pauta y dejamos todo el código en un notebook (Colab) y en el repositorio.", align="j")
    w.h2("Alcance")
    w.p("Caso, diseño con LLM y RAG, agente con herramientas, memoria y planificación, observabilidad y seguridad. Los datos son sintéticos.", align="j")
    w.h2("Propósito")
    w.p("Mostrar con evidencia que el diseño es adecuado para el caso y cuáles son sus límites.", align="j")
    w.h2("Definiciones, acrónimos y abreviaciones")
    w.table([["Término", "Significado"],
             ["LLM", "Modelo de lenguaje que entiende y escribe texto (aquí Groq u Ollama; opcional)."],
             ["RAG", "Buscar información (propia y externa) y dársela al sistema antes de decidir."],
             ["Agente", "Programa que decide y usa herramientas para cumplir una tarea."],
             ["LangGraph", "Biblioteca que organiza los pasos del agente como un grafo con estado."],
             ["Traza", "Registro de lo que hizo el agente con un evento (pasos, tiempos, resultado)."]], [3.2, 13.3])

    w.h1("1. Análisis del caso organizacional")
    w.p("Transportes Cordillera reparte 25 pedidos al día con 5 camiones y 10 clientes (3 son VIP). Hoy un despachador asigna "
        "los pedidos a mano. Cuando un camión se avería, un cliente VIP exige urgencia o una entrega falla, el plan se descuadra, "
        "se pierde el contexto de lo ocurrido y los clientes no se enteran a tiempo.", align="j")
    w.table([["Requerimiento", "Desafío"],
             ["Entender mensajes en lenguaje natural", "Redacciones distintas, errores de tipeo, datos faltantes, ids inventados"],
             ["Replanificar respetando capacidad, ventanas y turnos", "Un cambio mueve a varios pedidos; el plan debe seguir siendo válido"],
             ["Recordar lo ocurrido (hoy y en el pasado)", "Memoria de la jornada y casos parecidos de otros días"],
             ["Avisar a clientes y escalar lo dudoso", "No inventar datos; pasar al supervisor si no hay solución"],
             ["Poder auditar y mejorar", "Medir precisión, latencia y consistencia; proteger datos personales"]], [7.0, 9.5])

    w.h1("2. Diseño de la solución basada en LLM y RAG")
    w.h2("2.1 Formulación de prompts")
    w.p("Usamos dos prompts cortos con salida acotada, porque el modelo local previsto (qwen2.5:1.5b) es pequeño. "
        "(1) Clasificación: rol de despachador, lista cerrada de cinco categorías y salida estructurada (tipo + resumen de máximo 20 "
        "palabras), con temperatura 0. Si el LLM contradice a las reglas, ganan las reglas; \"nuevo_dia\" propuesto solo por el LLM se rechaza "
        "porque reinicia todo el plan. (2) Avisos a clientes: se parte de una plantilla con los datos reales y el LLM solo mejora el tono; "
        "se valida que conserve el número de pedido y la hora, si no se usa la plantilla. El texto completo está en docs/prompts.md.", align="j")
    w.h2("2.2 Pipeline RAG")
    w.p("Combina dos tipos de fuentes antes de decidir:", space_after=2)
    w.bullet(" incidentes pasados (ChromaDB, embeddings nomic-embed-text, umbral de similitud 0,60) y 7 políticas de la empresa "
             "(data/politicas). El incidente más parecido entrega una estrategia previa (por ejemplo, reintentar el mismo día).", lead="Internas:")
    w.bullet(" clima actual desde Open-Meteo (API gratuita, con caché local si no hay red) y tráfico por franja horaria (data/traffic.json). "
             "El clima aparece en el razonamiento como riesgo operativo bajo/medio/alto (se activa con EXTERNAL_RAG=1).", lead="Externas:")
    w.p("Si Ollama no responde, los embeddings degradan a un modo por hashing y el panel avisa; si el clima falla, se usa la última lectura guardada.", align="j")
    w.h2("2.3 Arquitectura")
    w.figure(DIAG / "arquitectura.png", 12.5, "Figura 1. Arquitectura: panel web → API FastAPI → agente LangGraph → herramientas, memoria y LLM.")
    w.p("El LLM clasifica y redacta; el control de contexto está en el estado del grafo (checkpointer por jornada) y en el filtro de "
        "recuperación (tipo de incidente y umbral). Las decisiones críticas las toma código determinista.", align="j")
    w.h2("2.4 Justificación de decisiones")
    w.table([["Decisión", "Motivo", "Limitación del modelo que cubre"],
             ["Reglas + LLM (las reglas prevalecen)", "El modelo pequeño confundió un mensaje en pruebas", "Alucinaciones y errores de un LLM de 1,5B"],
             ["Planificador determinista y validador", "Garantiza capacidad, ventanas y turnos", "Un LLM no calcula rutas de forma fiable"],
             ["LangGraph con estado persistente", "Flujos con ramas, reintentos y memoria por jornada", "Sin estado el agente olvida entre eventos"],
             ["ChromaDB + SQLite locales", "Gratis, sin servidores; trazabilidad en archivos", "No escala a muchas bodegas"],
             ["Groq / Ollama intercambiables", "Costo cero; el equipo no tiene GPU", "Dependencia de un proveedor"]], [4.6, 6.0, 5.9])

    w.h1("3. Desarrollo del agente funcional")
    w.h2("3.1 Herramientas de consulta, escritura y razonamiento")
    w.p("Consulta: flota, pedidos, tráfico, perfil del cliente, rutas, búsqueda semántica de incidentes y políticas, clima. "
        "Escritura: asignar pedidos, generar hojas de ruta (Markdown), avisar a clientes y supervisor, reprogramar, registrar incidentes. "
        "Razonamiento: clasificación de eventos con validación de ids contra la base de datos y redacción de avisos. "
        "Además hay un asistente ReAct de solo lectura que elige herramientas de consulta con tool-calling.", align="j")
    w.h2("3.2 Memoria y recuperación de contexto")
    w.p("Memoria corta: checkpointer SQLite de LangGraph con un thread_id por jornada (el historial persiste aunque se reinicie el programa; "
        "tras 3 replanes se avisa de inestabilidad). Memoria larga: ChromaDB con incidentes registrados; cada evento nuevo se guarda y queda "
        "disponible para el siguiente. En una jornada de 24 eventos el historial conservó los 25 registros y la RAM no creció (156,6 → 158,3 MB).", align="j")
    w.h2("3.3 Planificación y toma de decisiones")
    w.p("Puntaje de urgencia = prioridad × 100 + 50 si es VIP + 100 / holgura; asignación con capacidad; secuenciación por ventana horaria y "
        "tráfico; validación (capacidad, ventanas, turnos) y hasta 3 reparaciones locales; si no se logra, escala. Ante una avería reasigna; "
        "ante un VIP sube la prioridad a 4 y reordena; ante una entrega fallida reintenta hoy y al segundo fallo escala al supervisor.", align="j")
    w.h2("3.4 Orquestación y flujo de trabajo")
    w.figure(DIAG / "flujo_grafo.png", 14.0, "Figura 2. Grafo LangGraph: clasificar → recuperar contexto → actuar → planificar → validar/reparar → ejecutar → avisar → registrar.")

    w.h1("4. Observabilidad, trazabilidad y seguridad")
    w.h2("4.1 Métricas")
    w.p("Evaluación automática con 46 eventos etiquetados (8 tipos de variabilidad) y 14 de validación; cada evento deja una traza con tiempo por nodo.", space_after=2)
    w.table([["Métrica", "Resultado", "Interpretación"],
             ["Precisión (tipo de evento)", f"{P['accuracy_tipo']:.1%} (validación {R['validacion_holdout']['accuracy']:.1%})", "El 100 % es del conjunto de ajuste; la cifra que generaliza es la de validación"],
             ["Consistencia", "100 % clasificación · 100 % planes idénticos", "Esperable en modo reglas; bajará con un LLM"],
             ["Latencia p50 / p95", f"{L['p50_ms']:.0f} / {L['p95_ms']:.0f} ms (antes {A['latencia']['p50_ms']:.0f} / {A['latencia']['p95_ms']:.0f})", "Mejora tras agrupar escrituras"],
             ["Errores / escalamiento", f"0 % / {R['errores']['tasa_escalamiento']:.1%}", "Sin excepciones; escala lo dudoso"],
             ["Recursos", f"{R['recursos']['rss_mb_max']} MB RAM", "Sin fuga en 24 eventos"]], [4.4, 5.6, 6.5])
    w.h2("4.2 Análisis de registros y mejoras")
    w.p(f"En las trazas, el nodo execute consumía {A['latencia']['por_nodo']['execute']['media_ms']:.0f} ms (68 % del tiempo) por escribir fila por fila en SQLite; "
        f"con una sola transacción bajó a {L['por_nodo']['execute']['media_ms']:.0f} ms. También corregimos dos reglas de clasificación (\"choque\", \"El camión falló\"). "
        "En la validación apareció un fallo nuevo (\"no quiso recibir la carga\"), que dejamos como mejora: clasificador semántico validado por reglas, "
        "avisos asíncronos, Postgres + pgvector para varias bodegas, alertas por p95 y ampliar el conjunto de prueba.", align="j")
    w.figure(IMG / "comparacion_nodos.png", 10.5, "Figura 3. Latencia media por nodo antes y después de la optimización.")
    w.figure(IMG / "dashboard_resumen.jpg", 14.0, "Figura 4. Dashboard de observabilidad (http://127.0.0.1:8000/observabilidad). Las trazas también se ven en Langfuse (instalación local con Docker; la nube solo requiere cambiar LANGFUSE_HOST).")
    w.h2("4.3 Seguridad y uso responsable")
    w.p("Entrada limpiada y limitada a 500 caracteres; enmascarado de correo, RUT y teléfono antes del agente, de los logs y de Langfuse; "
        "detección de inyección de instrucciones; ids validados contra la base de datos; escalamiento humano ante dudas; API con clave opcional "
        "y cabeceras seguras; .env fuera de Git. Marco: Ley 19.628 y Ley 21.719 (finalidad y minimización). Riesgos abiertos: sesgo de la "
        "prioridad VIP, cifrado en reposo, retención de trazas y revisión legal con datos reales.", align="j")

    w.h1("5. Conclusiones y reflexiones individuales")
    w.p("Conclusión del equipo (resultados): el diseño híbrido (reglas + LLM + planificador determinista) cumple el caso y la observabilidad "
        "permitió corregir un cuello de botella y errores concretos. Limitaciones: datos sintéticos, 60 eventos, medición en modo reglas.", align="j")
    w.p("[Reflexión individual de Fabián Armijo: redactarla sin apoyo de IA (aprendizaje y contribución).]", italic=True)
    w.p("[Reflexión individual del segundo integrante: ídem.]", italic=True)
    w.h1("Declaración de uso de inteligencia artificial")
    w.p("Se usó Claude Code (Claude Sonnet 5.5, Anthropic) como apoyo para escribir y revisar código, pruebas, gráficos, el notebook y el "
        "borrador de este informe y de la presentación; el equipo debe revisar y validar el contenido. Las reflexiones individuales y las "
        "conclusiones personales deben ser redactadas por cada integrante sin IA.", align="j")
    w.h1("Referencias")
    for ref in [
        "Chase, H. (2022). LangChain [Software]. LangChain, Inc. https://github.com/langchain-ai/langchain",
        "LangChain, Inc. (2024). LangGraph documentation. https://langchain-ai.github.io/langgraph/",
        "Chroma. (2023). Chroma: the AI-native open-source embedding database. https://www.trychroma.com/",
        "Nussbaum, Z., Morris, J. X., Duderstadt, B., & Mulyar, A. (2024). Nomic Embed: Training a reproducible long context text embedder. arXiv:2402.01613.",
        "Yao, S., Zhao, J., Yu, D., Du, N., Shafran, I., Narasimhan, K., & Cao, Y. (2023). ReAct: Synergizing reasoning and acting in language models. ICLR. arXiv:2210.03629.",
        "Lewis, P., Perez, E., Piktus, A., et al. (2020). Retrieval-augmented generation for knowledge-intensive NLP tasks. NeurIPS. arXiv:2005.11401.",
        "Open-Meteo. (2024). Open-Meteo free weather API documentation. https://open-meteo.com/en/docs",
        "Langfuse. (2024). Langfuse documentation. https://langfuse.com/docs",
        "Ley 19.628 de 1999, sobre protección de la vida privada. Ley 21.719 de 2024, sobre protección y tratamiento de datos personales. Biblioteca del Congreso Nacional de Chile.",
        "Anthropic. (2026). Claude Code (Claude Sonnet 5.5) [Modelo de lenguaje]. https://www.anthropic.com"]:
        w.p(ref, size=9, space_after=1)
    w.h1("Anexos")
    w.p("Repositorio: https://github.com/fabiandresss/cordillera-agent · Notebook: notebooks/Cordillera_EFT.ipynb (Google Colab) · "
        "Dashboard: /observabilidad · Evidencia: docs/evidencia y docs/observabilidad.", size=9)


def build(pages):
    doc = Document(str(ep3.BASE))
    set_text(doc.paragraphs[6], "Agente de despacho y rutas con LLM, RAG y observabilidad")
    set_text(doc.paragraphs[7], "Transportes Cordillera · Evaluación Final Transversal")
    set_text(doc.paragraphs[19], "Diciembre 3, 2026")
    hp = doc.sections[0].header.paragraphs
    set_text(hp[0], "Informe de proyecto: Agente de despacho y rutas (versión final)")
    set_text(hp[2], "Duoc UC · Evaluación Final Transversal")
    set_cell(doc.tables[0].rows[1].cells[1], "Agente de despacho y rutas basado en LLM y RAG, con observabilidad y seguridad")
    set_cell(doc.tables[0].rows[2].cells[1], "03/12/2026")
    set_cell(doc.tables[1].rows[1].cells[0], "03/12/2026")
    set_cell(doc.tables[1].rows[1].cells[2], "Informe de la Evaluación Final Transversal")
    rebuild_toc(doc, 33, 50, TOC, pages)
    first = next(i for i, p in enumerate(doc.paragraphs) if p.style.name == "Heading 1" and p.text == "Introducción")
    drop_after(doc, first - 1)
    body(doc)
    doc.save(str(OUT))


if __name__ == "__main__":
    ep3.OUT, ep3.TOC = OUT, TOC
    build({})
    pages, pdf, _ = ep3.measure()
    build(pages)
    pages, pdf, pdfpath = ep3.measure()
    (ROOT / "docs" / "informe" / "Informe_EFT_ISY0101_Cordillera.pdf").write_bytes(pdfpath.read_bytes())
    print("páginas totales", len(pdf), "| faltan", [t for _, t in TOC if t not in pages])
