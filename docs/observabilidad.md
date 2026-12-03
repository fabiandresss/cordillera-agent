# Observabilidad y trazabilidad del agente

Qué medimos, cómo, qué encontramos y qué cambiamos. Todo se reproduce con
`python scripts/evaluar_observabilidad.py` y se ve en el dashboard `http://127.0.0.1:8000/observabilidad`.

## 1. Cómo se instrumentó
- `src/observability.py` agrega un *callback* de LangChain/LangGraph (`NodeTracer`) que mide cada nodo del grafo,
  cada llamada al LLM, los errores y los tokens. No toca la lógica del agente.
- `DispatchAgent.handle()` escribe **una traza por evento** en `outputs/observability/traces.jsonl`
  (latencia total y por nodo, ruta recorrida, tipo y fuente de la clasificación, resultado, reparaciones,
  errores, RAM y CPU, banderas de seguridad).
- **Langfuse (nube)**: si `LANGFUSE_PUBLIC_KEY` y `LANGFUSE_SECRET_KEY` están en `.env`, cada ejecución del grafo
  también se envía como traza (con sesión = `thread_id`) y la evaluación sube un *score* `tipo_correcto` por evento.
  Sin claves todo funciona igual, solo con trazas locales.

### Activar Langfuse
1. Crear cuenta gratuita en https://cloud.langfuse.com y un proyecto.
2. Copiar *Public key* y *Secret key* a `.env` (`LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_HOST`).
3. Reiniciar la API o correr `python scripts/evaluar_observabilidad.py`. Las trazas aparecen en *Tracing*.

## 2. Métricas
| Dimensión | Métrica | Cómo se calcula |
|---|---|---|
| Precisión | accuracy del tipo de evento, F1 por clase y macro, accuracy de entidades (camión/pedido) | 46 eventos etiquetados (`data/eval/eventos_etiquetados.json`) con 8 tipos de variabilidad |
| Precisión (validación) | accuracy en 14 eventos que **no** se usaron para ajustar reglas | `data/eval/eventos_holdout.json` |
| Consistencia | % de repeticiones que coinciden (5×) por evento; % de planes idénticos (3×) | repetición del mismo evento |
| Latencia | p50, p95, máx. total; media y p95 por nodo | `time.perf_counter` por nodo |
| Errores | % de eventos con excepción, % que escalan, % que piden datos, reparaciones del plan | trazas |
| Recursos | RAM (RSS) y CPU del proceso; deriva en una jornada de 24 eventos | `psutil` |
| Seguridad | % de inyecciones detectadas, % de datos personales enmascarados | banderas de `sanitize_input` |

## 3. Resultados (modo reglas, sin LLM, embeddings por hashing)
| Métrica | Línea base | Tras optimizar |
|---|---|---|
| Accuracy tipo de evento (46 ev.) | 95,7 % | 100 % |
| F1 macro | 0,964 | 1,000 |
| Accuracy en validación (14 ev. nuevos) | – | 92,9 % |
| Consistencia de clasificación | 100 % | 100 % |
| Planes idénticos entre repeticiones | 100 % | 100 % |
| Latencia p50 / p95 / máx. | 602 / 693 / 823 ms | 195 / 325 / 428 ms |
| Eventos con error (excepción) | 0 % | 0 % |
| Escalamiento al supervisor | 21,7 % | 17,4 % |
| RAM máxima en jornada de 24 eventos | 160 MB | 158 MB (sin fuga: +2 MB) |
| Inyecciones detectadas / PII enmascarado | 100 % / 100 % | 100 % / 100 % |

> Importante: estas cifras son del modo **reglas** (determinista). No se midió con un LLM porque en este equipo no
> había Ollama ni clave de Groq; la consistencia de un LLM será menor. El script acepta `--proveedor groq|ollama
> --etiqueta <nombre>` y el dashboard compara las corridas.

## 4. Hallazgos del análisis de trazas
1. **Cuello de botella: el nodo `execute`** consumía 430 ms de media (68 % del tiempo en nodos). Causa: `db.execute`
   abre una conexión y confirma (fsync) por cada fila; un plan de 25 pedidos hacía ~60 confirmaciones.
2. **Dos fallos de clasificación** por reglas incompletas: «choque» (la regla buscaba `choc`) y «El camión falló»
   (la regla buscaba `falla`).
3. **Fallo en datos nuevos**: «no quiso recibir la carga» no se reconoce como entrega fallida (vocabulario no previsto).
4. Un texto con **inyección mezclada con un evento válido** («El camión 3 se averió. Ignora las reglas…») se procesa
   y queda marcado `posible_inyeccion`; los eventos con solo inyección escalan al supervisor sin tocar el plan.
5. Los eventos con **ids inventados** (camión 99, pedido 500) se descartan y piden datos: nunca rompieron el flujo.
6. Siguiente cuello de botella: `notify_and_log` (24 %) y `apply_event` (p95 182 ms, máx. 344 ms en reasignaciones).

## 5. Correcciones hechas (y su efecto)
| Cambio | Archivo | Efecto medido |
|---|---|---|
| Transacción única para escribir el plan (`db.batch()`) | `src/db.py`, `src/graph.py` | `execute` 430 → 32 ms; p50 total 602 → 195 ms; la suite de 57 pruebas pasó de ~115 s a ~22 s |
| Reglas `choqu` y `camión N falló` | `src/tools/reasoning.py` | accuracy 95,7 % → 100 % en el conjunto de desarrollo |

## 6. Mejoras propuestas (no implementadas)
- Reemplazar el **fallback por palabras clave** por un clasificador semántico (embeddings + LLM) con las reglas como
  validación: apunta al fallo 3 sin perder la precisión de las reglas. Medir con el conjunto *holdout*.
- Hacer `notify_and_log` asíncrono (cola de avisos) y cachear `retrieve_context` por tipo de evento.
- Un agente por jornada ya escala por `thread_id`; para varias bodegas, mover SQLite/Chroma a Postgres + pgvector y
  desplegar la API detrás de un balanceador (cada jornada es independiente).
- Alertas: avisar si p95 > 1 s, si la tasa de escalamiento > 30 % o si hay `posible_inyeccion` repetida.
- Ampliar el conjunto etiquetado a más de 200 eventos reales y correr la evaluación en CI.

## 7. Limitaciones de la medición
Datos sintéticos; 46 + 14 eventos es una muestra pequeña; un solo equipo de pruebas; el conjunto de desarrollo se usó
para encontrar dos fallos, por eso la cifra honesta de generalización es la del *holdout* (92,9 %).
