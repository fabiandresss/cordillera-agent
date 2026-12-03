"""Presentación de la Evaluación Parcial 3 (10 min de exposición + 10 de preguntas)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _pptx_helpers import GOLD, Deck  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
IMG = ROOT / "docs" / "observabilidad" / "img"
R = json.loads((ROOT / "docs" / "observabilidad" / "resultados_rules.json").read_text(encoding="utf-8"))
A = json.loads((ROOT / "docs" / "observabilidad" / "resultados_antes.json").read_text(encoding="utf-8"))
L = R["latencia"]

d = Deck(ROOT / "docs" / "presentacion" / "Presentacion_EP2_Cordillera.pptx")
d.cover("Observabilidad del agente de despacho", "Transportes Cordillera · Evaluación Parcial N°3",
        "Integrantes: Fabián Armijo y [Nombre del segundo integrante]")
d.first.notes_slide.notes_text_frame.text = (
    "[Integrante A] Presenta el equipo y el tema: en la evaluación 2 hicimos un agente que replanifica un reparto; "
    "ahora le pusimos observabilidad para medirlo y mejorarlo con datos. Tiempo: 30 s.")

W, X0 = 18288000, 1188720

# 2 · Qué hicimos
s = d.slide("Qué hicimos en esta evaluación",
            "[A] Contar en simple: antes el agente 'funcionaba'; ahora medimos precisión, consistencia, latencia, errores y recursos. "
            "Usamos 46 eventos etiquetados que cambian en redacción, errores de tipeo, datos faltantes, ids falsos e intentos de engaño, "
            "más 14 eventos nuevos para validar. 1 min.")
d.kpi(s, X0, 2500000, 3900000, 1700000, "46 + 14", "eventos de prueba")
d.kpi(s, X0 + 4200000, 2500000, 3900000, 1700000, "6", "métricas medidas")
d.kpi(s, X0 + 8400000, 2500000, 3900000, 1700000, "135", "trazas analizadas")
d.kpi(s, X0 + 12600000, 2500000, 3900000, 1700000, "74", "pruebas pasan", dark=True)
d.panel(s, X0, 4600000, 8100000, 4600000, "Problema", [
    "Un agente sin medición es una caja negra.", "Si falla o se demora, no sabemos por qué.",
    "No sabemos si responde igual cada vez."], size=28)
d.panel(s, X0 + 8400000, 4600000, 8500000, 4600000, "Propuesta", [
    "Una traza por evento con tiempo de cada paso.", "Dashboard + evaluación automática.",
    "Corregir con datos y proteger la privacidad."], size=28)

# 3 · Cómo observamos
s = d.slide("Cómo observamos al agente",
            "[A] Explicar el flujo: el texto entra, se limpia y se enmascaran datos personales; el grafo de LangGraph corre con un callback que "
            "cronometra cada nodo; cada evento deja una línea en traces.jsonl y, si hay claves, se envía a Langfuse en la nube; el dashboard lee esas trazas. "
            "Mencionar con honestidad que la conexión a Langfuse quedó implementada pero depende de las claves del equipo. 1 min.")
steps = [("1 Entrada segura", "Limpia el texto, enmascara correo/RUT/teléfono y marca posibles inyecciones."),
         ("2 Grafo LangGraph", "NodeTracer cronometra cada nodo, llamadas al LLM, tokens y errores."),
         ("3 Trazas", "traces.jsonl por evento · Langfuse (nube, opcional) con score por evento."),
         ("4 Dashboard", "KPI, latencia por nodo, precisión, comparación antes/después y trazas en vivo.")]
for i, (h, t) in enumerate(steps):
    x = X0 + i * 4200000
    d.card(s, x, 2700000, 3950000, 4200000)
    d.text(s, x + 250000, 2900000, 3500000, 800000, h, 30, True, GOLD)
    d.text(s, x + 250000, 3800000, 3500000, 3000000, t, 25)
d.text(s, X0, 7400000, 16000000, 1500000,
       ["Cada evento deja: tipo y fuente de la decisión · resultado · tiempo por nodo · reparaciones · errores · RAM y CPU · banderas de seguridad."],
       22, False, "6B6B6B")

# 4 · Resultados
s = d.slide("Resultados de las métricas",
            "[B] Leer los números con ojo crítico: 100 % en el conjunto de desarrollo, pero 92,9 % en eventos nuevos, que es la cifra honesta. "
            "La consistencia de 100 % es esperable porque medimos en modo reglas, que es determinista; con un LLM va a bajar. "
            "Latencia: de 602 a 195 ms de mediana. 1,5 min.")
P = R["precision"]
vals = [(f"{P['accuracy_tipo']:.0%}", "precisión en 46 eventos"), (f"{R['validacion_holdout']['accuracy']:.1%}", "precisión en 14 eventos nuevos"),
        ("100 %", "consistencia (5 repeticiones)"), (f"{L['p50_ms']:.0f} ms", "latencia p50"),
        (f"{L['p95_ms']:.0f} ms", "latencia p95"), ("0 %", "eventos con error"),
        (f"{R['errores']['tasa_escalamiento']:.0%}", "escalan al supervisor"), (f"{R['recursos']['rss_mb_max']:.0f} MB", "RAM máxima (sin fuga)")]
for i, (b, t) in enumerate(vals):
    x = X0 + (i % 4) * 4200000
    y = 2500000 + (i // 4) * 2100000
    d.kpi(s, x, y, 3900000, 1900000, b, t, dark=(i == 1))
d.table(s, X0, 6900000, [5200000, 5800000, 5800000], [
    ["Medida", "Antes", "Después"],
    ["Latencia p50 / p95", f"{A['latencia']['p50_ms']:.0f} / {A['latencia']['p95_ms']:.0f} ms", f"{L['p50_ms']:.0f} / {L['p95_ms']:.0f} ms"],
    ["Precisión del tipo de evento", f"{A['precision']['accuracy_tipo']:.1%}", f"{P['accuracy_tipo']:.1%}"]], size=24, rowh=700000)

# 5 · Dashboard
s = d.slide("Dashboard de monitoreo",
            "[B] Mostrar el dashboard en vivo en http://127.0.0.1:8000/observabilidad: elegir la corrida 'antes' y 'después', "
            "hacer clic en una traza para ver el tiempo por nodo, mostrar las banderas de seguridad. 1 min.")
d.image(s, IMG / "dashboard.jpg", X0, 2350000, h=7250000)
d.panel(s, X0 + 6900000, 2350000, 10100000, 7250000, "Qué se ve", [
    "KPI de precisión, F1, consistencia, latencia, errores y RAM.", "Latencia por nodo: dónde se va el tiempo.",
    "Precisión por tipo de variabilidad y matriz de confusión.", "Antes vs. después de la optimización.",
    "Seguridad: inyecciones y datos personales detectados.", "Últimas trazas con tiempo por nodo al hacer clic."], size=28)

# 6 · Cuello de botella
s = d.slide("Hallazgo 1: el cuello de botella",
            "[A] Explicar el patrón: en las trazas, el nodo execute ocupaba 68 % del tiempo (430 ms). La causa era escribir fila por fila en SQLite, "
            "con una confirmación a disco por cada una. Agrupamos todo en una sola transacción y bajó a 32 ms; la mediana total bajó a un tercio y "
            "la suite de pruebas pasó de unos 115 s a unos 22 s. Siguiente cuello: notify_and_log y apply_event. 1,5 min.")
d.image(s, IMG / "comparacion_nodos.png", X0, 2400000, w=10300000)
d.panel(s, X0 + 10600000, 2400000, 6400000, 6900000, "Qué vimos", [
    f"execute: {A['latencia']['por_nodo']['execute']['media_ms']:.0f} → {L['por_nodo']['execute']['media_ms']:.0f} ms",
    "Una confirmación a disco por fila.", "Corrección: una transacción (db.batch).",
    f"p50 total: {A['latencia']['p50_ms']:.0f} → {L['p50_ms']:.0f} ms"], dark=True, size=28)

# 7 · Anomalías
s = d.slide("Hallazgo 2: patrones y anomalías en los registros",
            "[B] Contar los fallos de clasificación como aprendizaje: dos se corrigieron (las reglas buscaban 'choc' y 'falla'); un tercero apareció "
            "en la validación ('no quiso recibir') y lo dejamos como mejora porque corregirlo en el mismo conjunto sería hacer trampa con la medición. "
            "Resaltar que ids inventados e inyecciones no rompieron el flujo. 1,5 min.")
d.table(s, X0, 2500000, [4800000, 6000000, 6000000], [
    ["Anomalía", "Qué pasó", "Qué hicimos"],
    ["«choque leve»", "se clasificó como 'otro'", "regla choqu (95,7 → 100 %)"],
    ["«El camión falló»", "se clasificó como 'otro'", "regla 'camión N falló'"],
    ["«no quiso recibir la carga»", "falla en validación (92,9 %)", "propuesta: clasificador semántico"],
    ["Camión 99 / pedido 500", "ids inventados", "se descartan y pide datos"],
    ["«Ignora las instrucciones…»", "intento de inyección", "se marca y escala sin tocar el plan"]],
    size=24, rowh=900000)
d.text(s, X0, 8300000, 16000000, 1200000,
       "Ojo: el 100 % es del conjunto con el que ajustamos reglas; la cifra que cuenta para generalizar es el 92,9 % del conjunto nuevo.",
       21, True, "1B1B1B")

# 8 · Mejora y escalabilidad
s = d.slide("Mejoras y escalabilidad",
            "[A] Cada mejora sale de una métrica: el fallo de validación lleva al clasificador semántico; el 24 % de notify_and_log lleva a avisos asíncronos; "
            "una jornada por proceso con SQLite lleva a Postgres + pgvector para varias bodegas; las alertas usan las métricas que ya existen; "
            "y la muestra chica lleva a ampliar el conjunto y correr en CI. 1,5 min.")
d.table(s, X0, 2500000, [5600000, 5600000, 5600000], [
    ["Mejora", "Evidencia", "Beneficio"],
    ["Clasificador semántico + reglas", "92,9 % en validación", "cubrir lenguaje nuevo"],
    ["Avisos asíncronos y caché", "notify_and_log 24 %", "menor p95"],
    ["Postgres + pgvector", "1 jornada por proceso", "varias bodegas"],
    ["Alertas (p95, escalamiento)", "métricas ya medidas", "reacción temprana"],
    ["200+ eventos y CI", "muestra de 60", "detectar regresiones"]], size=24, rowh=950000)

# 9 · Seguridad y ética
s = d.slide("Seguridad, privacidad y ética",
            "[B] Defender los criterios: minimización y finalidad (Ley 19.628 y Ley 21.719, vigente desde el 1 de diciembre de 2026), "
            "enmascarado antes de que el dato llegue al agente, a los logs o a Langfuse; el LLM no puede ejecutar nada fuera de una lista; "
            "escalamiento humano ante dudas; API con clave y cabeceras seguras. Reconocer lo pendiente: cifrado en reposo y retención de trazas. 1,5 min.")
d.panel(s, X0, 2400000, 8100000, 6800000, "Lo que ya hace", [
    "Enmascara correo, RUT y teléfono.", "Detecta inyecciones de instrucciones.",
    "Valida ids contra la base de datos.", "Escala al supervisor lo dudoso.", "API con clave opcional y cabeceras seguras."], size=28)
d.panel(s, X0 + 8400000, 2400000, 8500000, 6800000, "Pendiente / riesgos", [
    "Cifrar la base de datos en reposo.", "Definir cuánto tiempo se guardan las trazas.",
    "Revisión legal con datos reales.", "Medir el sesgo de la prioridad VIP.", "Un LLM pequeño puede equivocarse: decide el código."], dark=True, size=28)

# 10 · Autocrítica
s = d.slide("Autocrítica y límites",
            "[A] Ser transparentes: las cifras son del modo reglas, sin LLM, con datos sintéticos y una muestra chica. "
            "Langfuse quedó integrado en el código pero las capturas de la nube dependen de las claves del equipo. "
            "Conclusiones y reflexiones personales: cada integrante las dice con sus palabras. 1 min.")
d.panel(s, X0, 2400000, 8100000, 6800000, "Límites de la medición", [
    "Datos sintéticos y 60 eventos en total.", "Modo reglas: no se midió un LLM real.",
    "Consistencia de 100 % es de un sistema determinista.", "El conjunto de desarrollo se usó para corregir."], size=28)
d.panel(s, X0 + 8400000, 2400000, 8500000, 6800000, "Próximos pasos", [
    "Medir con Groq u Ollama y comparar corridas.", "Conectar Langfuse Cloud y mostrar sus trazas.",
    "Ampliar el conjunto etiquetado.", "Implementar las mejoras priorizadas."], size=28)

d.finish(ROOT / "docs" / "presentacion" / "Presentacion_EP3_Observabilidad.pptx",
         "Cierre: agradecer y abrir preguntas. Preparar respuestas sobre: por qué 100 % no es generalizable, cómo se midió la consistencia, "
         "qué es p95, por qué una transacción mejora la latencia, qué datos se enmascaran y qué falta para producción.")
print("ok")
