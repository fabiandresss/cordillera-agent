# Seguridad, privacidad y uso responsable

| Riesgo | Protocolo implementado | Dónde | Evidencia |
|---|---|---|---|
| Inyección de instrucciones (prompt injection) | Detección por patrones y bandera `posible_inyeccion`; el LLM solo clasifica entre 5 tipos (salida estructurada) y el agente solo ejecuta herramientas de una lista fija; ids validados contra la BD | `src/observability.py`, `src/tools/reasoning.py` | `tests/test_observability.py`, 4 casos del grupo `inyeccion` |
| Fuga de datos personales | Enmascarado de correo, RUT y teléfono **antes** de entrar al grafo, a los logs y a Langfuse | `mask_pii` en `DispatchAgent.handle` | `test_dato_personal_no_llega_al_log_del_agente` |
| Entradas abusivas | Largo máx. 500, caracteres de control eliminados, validación Pydantic (422) | `sanitize_input`, `api/main.py` | pruebas de API |
| Alucinaciones del LLM | Reglas prevalecen sobre el LLM; ids inventados se descartan; mensajes del LLM se validan y si no conservan los datos se usa plantilla | `reasoning.py`, `graph.py` | escenarios 6, 7 |
| Decisiones sin supervisión humana | Escalamiento al supervisor ante eventos desconocidos, fallos repetidos, plan imposible o inestabilidad | `graph.py` | escenarios 3, 5, 8 |
| Acceso no autorizado a la API | `API_KEY` opcional (cabecera `X-API-Key` en POST) y cabeceras seguras | `api/main.py` | prueba de API |
| Secretos | `.env` ignorado por Git; claves de Groq y Langfuse solo por variables de entorno | `.gitignore` | repo |
| Trazabilidad y auditoría | Traza por evento con hora, ruta de nodos, fuente de la decisión y resultado | `traces.jsonl`, Langfuse | dashboard |
| Dependencia de un proveedor | Degradación a reglas si el LLM o los embeddings fallan; clima externo con caché | `llm.py`, `external.py` | escenario 6 |

## Normativa considerada (Chile)
- **Ley 19.628** sobre protección de la vida privada (vigente) y **Ley 21.719** de protección de datos personales
  (publicada en diciembre de 2024, con entrada en vigencia el 1 de diciembre de 2026): principios de licitud,
  finalidad, proporcionalidad y minimización. Se aplicó minimización (se enmascaran datos que el agente no necesita)
  y finalidad (los datos solo se usan para planificar el reparto).
- Transparencia: los avisos a clientes son redactados por el agente; en producción deben indicar que son automáticos.
- Un agente no debe tomar decisiones con efecto legal sobre personas sin intervención humana: aquí solo planifica
  rutas y escala lo dudoso.

## Riesgos éticos y límites
- Sesgo de prioridades: la prioridad VIP puede perjudicar a clientes normales; se documenta la fórmula en `docs/planificacion.md`.
  Pendiente: medir cuántos pedidos normales se desplazan por cada VIP urgente (las trazas ya registran las reparaciones).
- Un LLM pequeño puede equivocarse: por eso las decisiones críticas son código determinista.
- Las fuentes externas (clima) pueden fallar o ser incorrectas: se informa la fuente en el log y se usa caché.
- Pendiente para producción: cifrado en reposo de SQLite/Chroma, rotación de claves, política de retención de trazas
  (hoy no hay borrado automático) y revisión legal de los datos de clientes reales.
