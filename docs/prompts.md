# Prompts del agente y su justificación

Los prompts son cortos y con salida estructurada porque el modelo local previsto (`qwen2.5:1.5b`) es pequeño.

## 1. Clasificación de eventos (`src/tools/reasoning.py → classify_with_llm`)
```
Eres el despachador de una empresa de transporte. Clasifica el evento en UNA categoría:
- nuevo_dia: inicio de jornada / planificar el día
- averia: un camión tiene una avería, falla o accidente
- vip_urgente: un cliente VIP pide urgencia o adelantar un pedido
- entrega_fallida: no se pudo entregar (ausente, rechazo, dirección incorrecta)
- otro: cualquier otra cosa

Evento: {texto}
```
- **Rol + lista cerrada de categorías**: reduce la ambigüedad y permite validar la salida.
- **`with_structured_output(EventClassification)`**: devuelve `tipo` (enum) y `resumen` (≤20 palabras); la salida no
  puede inventar categorías.
- **Validación posterior**: las reglas prevalecen si discrepan; `nuevo_dia` propuesto solo por el LLM se rechaza
  porque reinicia todo el plan.
- `temperature=0` para minimizar la variabilidad.

## 2. Redacción de avisos a clientes (`src/graph.py → _write_message`)
```
Reescribe este aviso para un cliente con tono amable, en español, máximo 2 frases, sin saludos extra ni comentarios.
Conserva el número de pedido y las horas EXACTAS.

{plantilla_base}
```
- Se parte de una **plantilla con los datos reales** (RAG interno de BD) y el LLM solo mejora el tono.
- Se valida que conserve el nº de pedido y la hora (`_valid_llm_message`); si no, se usa la plantilla.
- Presupuesto de 3 llamadas por evento para acotar latencia.

## 3. Asistente de consultas (`src/qa_agent.py`)
Agente ReAct con herramientas de solo lectura (flota, pedidos, tráfico, cliente, rutas, memoria). El prompt de
sistema le indica responder solo con datos devueltos por las herramientas, decir «no lo sé» si no hay dato y no
modificar nada.

## 4. Contexto RAG que se inyecta
- **Interno**: incidentes pasados parecidos (ChromaDB, similitud ≥ umbral) y la política aplicable (`data/politicas`).
- **Externo**: clima actual (Open-Meteo, `EXTERNAL_RAG=1`) y tráfico por franja (`data/traffic.json`).
