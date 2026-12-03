"""Punto de entrada del agente: ejecuta eventos sobre el grafo con memoria."""
import copy
import time
import uuid
from datetime import datetime

from . import config, memory, observability
from .graph import build_graph

_FRESH = {
    "classification": None, "context": [], "policies": [], "hint": None, "plan": None,
    "prev_plan": {}, "violations": [], "repair_count": 0, "escalated": False,
    "needs_info": None, "notifications": [], "decision": None, "needs_plan": False,
    "outcome": "", "log": [],
}


class DispatchAgent:
    """Agente de despacho con memoria corta (checkpointer) y larga (Chroma)."""

    def __init__(self, thread_id: str | None = None, persist: bool = True, index: bool = True):
        self.thread_id = thread_id or f"jornada-{uuid.uuid4().hex[:10]}"
        self.last_trace_id = None
        self.graph = build_graph(memory.get_checkpointer() if persist else None)
        if index:
            memory.index_all()

    @property
    def _cfg(self):
        return {"configurable": {"thread_id": self.thread_id}}

    def handle(self, event_text: str) -> dict:
        """Procesa un evento y devuelve el estado final (con el log de razonamiento).

        Cada ejecución queda registrada (latencia por nodo, errores, recursos) y, si hay claves
        de Langfuse en el .env, también se envía como traza a la nube."""
        text, flags = observability.sanitize_input(event_text)
        tracer = observability.NodeTracer()
        lf = observability.langfuse_handler()
        cfg = {**self._cfg, "callbacks": [tracer] + ([lf] if lf else []),
               "metadata": {"langfuse_session_id": self.thread_id,
                            "langfuse_tags": ["cordillera", config.llm_provider()]}}
        before = observability.resources()
        t0 = time.perf_counter()
        error = None
        state: dict = {}
        try:
            state = self.graph.invoke({**copy.deepcopy(_FRESH), "event_text": observability.mask_pii(text)}, cfg)
            return state
        except Exception as e:
            error = {"nodo": "grafo", "error": type(e).__name__, "detalle": str(e)[:160]}
            raise
        finally:
            ms = (time.perf_counter() - t0) * 1000
            after = observability.resources()
            c = state.get("classification") or {}
            trace_id = getattr(lf, "last_trace_id", None) if lf else None
            self.last_trace_id = trace_id
            observability.write_trace({
                "ts": datetime.now().isoformat(timespec="seconds"),
                "thread_id": self.thread_id,
                "evento": observability.mask_pii(text),
                "banderas": flags,
                "tipo": c.get("tipo"),
                "fuente": (c.get("source") or "")[:40],
                "resultado": state.get("outcome") or ("error" if error else ""),
                "latencia_ms": round(ms, 1),
                "nodos_ms": {k: round(v, 2) for k, v in tracer.nodes.items()},
                "ruta": tracer.node_order,
                "llm_llamadas": tracer.llm_calls,
                "llm_ms": round(tracer.llm_ms, 1),
                "tokens": tracer.tokens,
                "reparaciones": state.get("repair_count", 0),
                "escalado": bool(state.get("escalated")),
                "errores": tracer.errors + ([error] if error else []),
                "rss_mb": after.get("rss_mb"),
                "cpu_ms": round((after.get("cpu_s", 0) - before.get("cpu_s", 0)) * 1000, 1) if after else None,
                "proveedor": config.llm_provider(),
                "langfuse_trace_id": trace_id,
            })
            observability.langfuse_flush()

    def state(self) -> dict:
        """Estado persistido de la jornada (memoria corta)."""
        snap = self.graph.get_state(self._cfg)
        return dict(snap.values) if snap else {}
