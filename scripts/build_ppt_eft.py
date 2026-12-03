"""Presentación de apoyo para la defensa individual de la Evaluación Final Transversal (máx. 10 min)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pptx_helpers import GOLD, Deck  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
IMG, DIAG = ROOT / "docs" / "observabilidad" / "img", ROOT / "docs" / "diagramas"
R = json.loads((ROOT / "docs" / "observabilidad" / "resultados_rules.json").read_text(encoding="utf-8"))
A = json.loads((ROOT / "docs" / "observabilidad" / "resultados_antes.json").read_text(encoding="utf-8"))
L, P = R["latencia"], R["precision"]
X0 = 1188720

d = Deck(ROOT / "docs" / "presentacion" / "Presentacion_EP2_Cordillera.pptx")
d.cover("Agente de despacho y rutas", "Transportes Cordillera · Evaluación Final Transversal",
        "Defensa individual · [Nombre del estudiante]", "Docente: [Nombre del docente]")
d.first.notes_slide.notes_text_frame.text = (
    "Reunión ejecutiva: me presento ante la dirección de la empresa. Tengo 10 minutos: caso y solución (2), demostración y arquitectura (3), "
    "observabilidad, mejoras y ética (3), decisiones y preguntas (2).")

s = d.slide("El caso y la solución",
            "IE1, IE4, IE8. Explicar el problema con mis palabras: asignación manual, cualquier imprevisto descuadra el plan, se pierde el contexto y "
            "no se avisa a tiempo. La solución es un agente que entiende el mensaje, recuerda casos parecidos, replanifica con reglas verificables, "
            "avisa y deja trazabilidad. Por qué es adecuada: usa un LLM solo donde aporta (entender y redactar) y código determinista donde hay que "
            "garantizar (capacidad, horarios). 2 min.")
d.panel(s, X0, 2400000, 8100000, 4300000, "El problema", [
    "Pedidos asignados a mano a 5 camiones.", "Avería, VIP urgente o entrega fallida descuadran el plan.",
    "Se pierde el contexto y no se avisa a tiempo."], size=28)
d.panel(s, X0 + 8400000, 2400000, 8500000, 4300000, "La solución", [
    "Agente que entiende el mensaje y replanifica.", "RAG con casos pasados, políticas y clima.",
    "Valida, avisa y escala al supervisor."], dark=True, size=28)
d.kpi(s, X0, 7000000, 3900000, 1800000, "25", "pedidos al día")
d.kpi(s, X0 + 4200000, 7000000, 3900000, 1800000, "5", "camiones")
d.kpi(s, X0 + 8400000, 7000000, 3900000, 1800000, "10", "clientes (3 VIP)")
d.kpi(s, X0 + 12600000, 7000000, 3900000, 1800000, "74", "pruebas pasan", dark=True)

s = d.slide("Prompts y RAG interno + externo",
            "IE1, IE2. Prompt de clasificación: rol, categorías cerradas, salida estructurada y temperatura 0; las reglas validan al LLM. "
            "Prompt de avisos: plantilla con datos reales y el LLM solo mejora el tono; se valida que conserve pedido y hora. "
            "RAG: interno (incidentes en ChromaDB, 7 políticas) y externo (clima de Open-Meteo y tráfico por franja). Si falla una fuente, "
            "el agente degrada y avisa. 1,5 min.")
d.panel(s, X0, 2400000, 5300000, 6800000, "Prompts", [
    "Rol + 5 categorías cerradas.", "Salida estructurada, temperatura 0.", "Las reglas prevalecen sobre el LLM.",
    "Avisos: plantilla + tono del LLM, validados."], size=26)
d.panel(s, X0 + 5600000, 2400000, 5300000, 6800000, "Fuentes internas", [
    "Incidentes pasados (ChromaDB).", "7 políticas de la empresa.", "Similitud ≥ 0,60 para aceptar un caso.",
    "Embeddings nomic-embed-text."], size=26)
d.panel(s, X0 + 11200000, 2400000, 5700000, 6800000, "Fuentes externas", [
    "Clima (Open-Meteo) → riesgo operativo.", "Tráfico por franja horaria.", "Sin red: caché local y aviso en el log."],
    dark=True, size=26)

s = d.slide("Arquitectura",
            "IE3, IE4. Mostrar el diagrama: panel web → API FastAPI → agente LangGraph → herramientas, memoria y LLM. Decisiones: LangGraph por el "
            "estado y las ramas; planificador determinista porque un LLM pequeño no garantiza capacidad ni horarios; SQLite y ChromaDB por costo cero; "
            "Groq/Ollama intercambiables. Limitación del modelo: un LLM de 1,5B se equivoca, por eso las reglas prevalecen. 1,5 min.")
d.image(s, DIAG / "arquitectura.png", X0, 2300000, w=10800000)
d.panel(s, X0 + 11100000, 2300000, 5800000, 7000000, "Por qué así", [
    "Reglas + LLM: el modelo pequeño se equivoca.", "Planificador determinista: garantiza restricciones.",
    "Estado persistente por jornada.", "Todo gratuito y local."], dark=True, size=26)

s = d.slide("El agente en acción",
            "IE5, IE6, IE7. DEMO EN VIVO (http://127.0.0.1:8000): 1) 'Inicio de jornada' → 25 entregas planificadas; 2) 'A las 11:00 el camión 3 se averió' "
            "→ reasigna y avisa, mostrar memoria larga y clima; 3) 'El cliente VIP del pedido 14 necesita su entrega antes de las 12:00' → prioridad 4; "
            "4) 'Cliente ausente en el pedido 11' dos veces → reintento y luego escalamiento. Explicar las herramientas de consulta, escritura y razonamiento. 3 min.")
d.table(s, X0, 2400000, [4700000, 6000000, 6200000], [
    ["Evento", "Qué decide el agente", "Capacidad que muestra"],
    ["Inicio de jornada", "Planifica 25 entregas, valida y repara", "Planificación"],
    ["Avería del camión 3", "Reasigna sin perder pedidos y avisa", "Memoria larga + herramientas de escritura"],
    ["VIP urgente (pedido 14)", "Prioridad 4, hora límite y reordena", "Toma de decisiones"],
    ["Entrega fallida ×2", "Reintenta hoy; al 2.º fallo escala", "Memoria corta + política"],
    ["Mensaje ambiguo", "Pide datos o escala; no inventa", "Seguridad del razonamiento"]], size=24, rowh=950000)

s = d.slide("Resultados de observabilidad",
            "IE9. Mostrar el dashboard: precisión, consistencia, latencia y recursos. Interpretar con autocrítica: 100 % en el conjunto con que ajustamos "
            "reglas, pero 92,9 % en eventos nuevos; la consistencia es 100 % porque el modo reglas es determinista. La latencia bajó de 602 a 195 ms "
            "(mediana) al agrupar escrituras. 1,5 min.")
vals = [(f"{P['accuracy_tipo']:.0%}", "precisión (46 eventos)"), (f"{R['validacion_holdout']['accuracy']:.1%}", "validación (14 nuevos)"),
        ("100 %", "consistencia"), (f"{L['p50_ms']:.0f} ms", "p50 (antes 602)")]
for i, (b, t) in enumerate(vals):
    d.kpi(s, X0 + i * 4200000, 2400000, 3900000, 1800000, b, t, dark=(i == 1))
d.image(s, IMG / "dashboard.jpg", X0, 4500000, h=5100000)
d.image(s, IMG / "comparacion_nodos.png", X0 + 4500000, 4500000, w=7600000)
d.text(s, X0 + 12300000, 4700000, 4600000, 4600000,
       ["Cuello de botella: execute 430 → 32 ms.", "Fallo en validación: «no quiso recibir la carga».", "0 % de errores; 17 % escala al supervisor."], 22)

s = d.slide("Mejoras, seguridad y ética",
            "IE11, IE12. Mejoras con evidencia: clasificador semántico (fallo en validación), avisos asíncronos (24 % del tiempo), Postgres + pgvector "
            "para varias bodegas, alertas por p95. Seguridad: enmascarado de datos personales antes del agente y de los logs, detección de inyección, "
            "ids validados, API con clave, escalamiento humano. Normativa: Ley 19.628 y Ley 21.719. Dilemas éticos: sesgo de la prioridad VIP, "
            "decisiones automáticas sobre clientes, datos personales. Riesgos abiertos: cifrado en reposo y retención de trazas. 2 min.")
d.panel(s, X0, 2400000, 8100000, 6800000, "Mejoras (con evidencia)", [
    "Clasificador semántico validado por reglas.", "Avisos asíncronos y caché de contexto.", "Postgres + pgvector para varias bodegas.",
    "Alertas por p95 y escalamiento.", "200+ eventos y evaluación en CI."], size=26)
d.panel(s, X0 + 8400000, 2400000, 8500000, 6800000, "Seguridad y ética", [
    "Enmascara correo, RUT y teléfono.", "Detecta inyecciones; valida ids.", "Escalamiento humano ante dudas.",
    "Ley 19.628 y Ley 21.719.", "Pendiente: cifrado y retención de trazas."], dark=True, size=26)

d.finish(ROOT / "docs" / "presentacion" / "Presentacion_EFT_Cordillera.pptx",
         "Cierre ejecutivo: resumir en una frase el valor (replanifica con trazabilidad y seguridad) y abrir preguntas. Preparar: por qué reglas "
         "sobre LLM, qué es RAG y qué fuentes usa, cómo se mide la consistencia, qué falta para producción, qué dilemas éticos hay.")
print("ok")
