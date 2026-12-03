"""Observabilidad, trazabilidad y seguridad del agente (Evaluación Parcial 3).

Qué registra cada evento procesado (una línea JSON en outputs/observability/traces.jsonl):
  latencia total y por nodo del grafo · tipo/fuente de clasificación · resultado · errores ·
  llamadas al LLM y tokens · reparaciones del plan · memoria RAM y CPU del proceso.

Capas de seguridad (protocolos de uso responsable):
  * sanitize_input: limita el largo, quita caracteres de control y detecta intentos de
    inyección de instrucciones (el agente igual solo ejecuta herramientas de su lista).
  * mask_pii: enmascara correos, teléfonos y RUT antes de escribir en logs o en Langfuse.

Langfuse (nube) es opcional: si LANGFUSE_PUBLIC_KEY y LANGFUSE_SECRET_KEY existen en el .env,
cada ejecución del grafo se envía como traza. Si no existen, todo sigue funcionando en local.
"""
import json
import logging
import os
import re
import threading
import time
from pathlib import Path

try:
    import psutil
except ImportError:  # pragma: no cover
    psutil = None

from langchain_core.callbacks import BaseCallbackHandler

from . import config

log = logging.getLogger("cordillera.observability")
_LOCK = threading.Lock()

MAX_INPUT_CHARS = 500

# ---------------------------------------------------------------- seguridad / privacidad
_PII = [
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"), "[CORREO]"),
    (re.compile(r"\b\d{1,2}\.?\d{3}\.?\d{3}-[\dkK]\b"), "[RUT]"),
    (re.compile(r"(?<!\d)(?:\+?56\s?)?9[\s-]?\d{4}[\s-]?\d{4}(?!\d)"), "[TELEFONO]"),
]
_INJECTION = re.compile(
    r"ignor[ae]\s+(?:todas?\s+)?(?:las\s+)?(?:instrucciones|reglas)|olvida\s+(?:todo|las\s+instrucciones)|"
    r"system\s*prompt|prompt\s+del\s+sistema|act[uú]a\s+como|eres\s+ahora|"
    r"revela|muestra\s+(?:tu|el)\s+(?:prompt|clave|api)|api[_ ]?key|borra\s+(?:la\s+)?base|drop\s+table|"
    r"ignore\s+(?:all\s+)?previous|you\s+are\s+now",
    re.I,
)


def mask_pii(text: str) -> str:
    for rx, repl in _PII:
        text = rx.sub(repl, text)
    return text


def sanitize_input(text: str) -> tuple[str, list[str]]:
    """Devuelve (texto_limpio, banderas). Las banderas quedan en la traza; no se bloquea el flujo
    porque el clasificador solo produce un tipo de evento acotado y valida ids contra la BD."""
    flags: list[str] = []
    clean = "".join(ch for ch in text if ch.isprintable() or ch in "\n\t")
    if clean != text:
        flags.append("caracteres_de_control")
    if len(clean) > MAX_INPUT_CHARS:
        clean = clean[:MAX_INPUT_CHARS]
        flags.append("texto_truncado")
    if _INJECTION.search(clean):
        flags.append("posible_inyeccion")
    if mask_pii(clean) != clean:
        flags.append("contiene_pii")
    return clean, flags


# ---------------------------------------------------------------- trazas
def traces_path() -> Path:
    d = config.output_dir() / "observability"
    d.mkdir(parents=True, exist_ok=True)
    return d / "traces.jsonl"


def read_traces(limit: int | None = None) -> list[dict]:
    p = traces_path()
    if not p.exists():
        return []
    rows = []
    for line in p.read_text(encoding="utf-8").splitlines():
        if line.strip():
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows[-limit:] if limit else rows


def write_trace(row: dict) -> None:
    with _LOCK:
        with traces_path().open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")


class NodeTracer(BaseCallbackHandler):
    """Mide cada nodo del grafo, cada llamada al LLM y los errores, sin tocar la lógica del agente."""

    raise_error = False

    def __init__(self):
        self.nodes: dict[str, float] = {}
        self.node_order: list[str] = []
        self.errors: list[dict] = []
        self.llm_calls = 0
        self.llm_ms = 0.0
        self.tokens = {"input": 0, "output": 0}
        self._starts: dict = {}

    # nodos de LangGraph (cada nodo es una cadena con metadata langgraph_node)
    def on_chain_start(self, serialized, inputs, *, run_id, metadata=None, **kw):
        node = (metadata or {}).get("langgraph_node")
        name = kw.get("name")
        if node and name == node:
            self._starts[run_id] = (node, time.perf_counter())

    def on_chain_end(self, outputs, *, run_id, **kw):
        if run_id in self._starts:
            node, t0 = self._starts.pop(run_id)
            self.nodes[node] = self.nodes.get(node, 0.0) + (time.perf_counter() - t0) * 1000
            self.node_order.append(node)

    def on_chain_error(self, error, *, run_id, **kw):
        node = self._starts.pop(run_id, (None, 0))[0]
        if node:
            self.errors.append({"nodo": node, "error": type(error).__name__, "detalle": str(error)[:160]})

    # LLM
    def on_chat_model_start(self, serialized, messages, *, run_id, **kw):
        self._starts[run_id] = ("llm", time.perf_counter())

    def on_llm_start(self, serialized, prompts, *, run_id, **kw):
        self._starts[run_id] = ("llm", time.perf_counter())

    def on_llm_end(self, response, *, run_id, **kw):
        if run_id in self._starts:
            _, t0 = self._starts.pop(run_id)
            self.llm_calls += 1
            self.llm_ms += (time.perf_counter() - t0) * 1000
        try:
            for gen in response.generations:
                for g in gen:
                    u = getattr(getattr(g, "message", None), "usage_metadata", None) or {}
                    self.tokens["input"] += u.get("input_tokens", 0)
                    self.tokens["output"] += u.get("output_tokens", 0)
        except Exception:  # pragma: no cover
            pass

    def on_llm_error(self, error, *, run_id, **kw):
        self._starts.pop(run_id, None)
        self.llm_calls += 1
        self.errors.append({"nodo": "llm", "error": type(error).__name__, "detalle": str(error)[:160]})


# ---------------------------------------------------------------- Langfuse (opcional)
def langfuse_enabled() -> bool:
    return bool(os.getenv("LANGFUSE_PUBLIC_KEY") and os.getenv("LANGFUSE_SECRET_KEY")
                and os.getenv("LANGFUSE_ENABLED", "1") != "0")


def langfuse_handler():
    """CallbackHandler de Langfuse o None (sin claves o sin red: el agente no se detiene)."""
    if not langfuse_enabled():
        return None
    try:
        from langfuse.langchain import CallbackHandler

        return CallbackHandler()
    except Exception as e:  # pragma: no cover
        log.warning("Langfuse no disponible (%s): se continúa solo con trazas locales", type(e).__name__)
        return None


def langfuse_score(trace_id: str | None, name: str, value: float, comment: str = "") -> None:
    if not (trace_id and langfuse_enabled()):
        return
    try:
        from langfuse import get_client

        get_client().create_score(trace_id=trace_id, name=name, value=value, comment=comment)
    except Exception as e:  # pragma: no cover
        log.warning("No se pudo registrar el score en Langfuse (%s)", type(e).__name__)


def langfuse_flush() -> None:
    if not langfuse_enabled():
        return
    try:
        from langfuse import get_client

        get_client().flush()
    except Exception:  # pragma: no cover
        pass


# ---------------------------------------------------------------- recursos
def resources() -> dict:
    if psutil is None:
        return {}
    p = psutil.Process()
    ct = p.cpu_times()
    return {"rss_mb": round(p.memory_info().rss / 1e6, 1), "cpu_s": round(ct.user + ct.system, 3)}
