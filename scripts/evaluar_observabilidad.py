"""Evaluación de observabilidad del agente (Parcial 3 / EFT).

Mide precisión, consistencia, latencia, errores y uso de recursos sobre escenarios con
variabilidad de datos (data/eval/eventos_etiquetados.json) y deja los resultados en
docs/observabilidad/ (JSON + gráficos) y las trazas en outputs/observability/traces.jsonl.

    python scripts/evaluar_observabilidad.py [--proveedor rules|ollama|groq] [--repeticiones 5]
"""
import argparse
import json
import os
import statistics as st
import sys
import tempfile
import time
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

ap = argparse.ArgumentParser()
ap.add_argument("--proveedor", default=None, help="rules | ollama | groq (por defecto, el del .env)")
ap.add_argument("--embeddings", default="fake")
ap.add_argument("--repeticiones", type=int, default=5)
ap.add_argument("--largo", type=int, default=24, help="eventos de la jornada prolongada")
ap.add_argument("--etiqueta", default="rules")
args = ap.parse_args()

work = Path(tempfile.mkdtemp(prefix="cordillera_eval_"))
os.environ["CORDILLERA_STATE_DIR"] = str(work / "state")
os.environ["CORDILLERA_OUTPUT_DIR"] = str(work / "out")
os.environ["EMBEDDINGS_PROVIDER"] = args.embeddings
os.environ.setdefault("SIMILARITY_THRESHOLD", "0.25")
if args.proveedor:
    os.environ["LLM_PROVIDER"] = args.proveedor

from src import config, observability, world  # noqa: E402
from src.agent import DispatchAgent  # noqa: E402
from src.tools import reasoning  # noqa: E402

DOCS = ROOT / "docs" / "observabilidad"
IMG = DOCS / "img"
IMG.mkdir(parents=True, exist_ok=True)
DATA = json.loads((ROOT / "data" / "eval" / "eventos_etiquetados.json").read_text(encoding="utf-8"))
TIPOS = ["nuevo_dia", "averia", "vip_urgente", "entrega_fallida", "otro"]


def pct(vals, p):
    if not vals:
        return None
    v = sorted(vals)
    k = (len(v) - 1) * p / 100
    f = int(k)
    c = min(f + 1, len(v) - 1)
    return round(v[f] + (v[c] - v[f]) * (k - f), 1)


def plan_signature(state):
    plan = state.get("plan") or {}
    return json.dumps(sorted((s["order_id"], s["truck_id"], s["eta"]) for s in plan.get("stops", [])))


# ------------------------------------------------------------ A. precisión por evento (flujo completo)
print(f"[A] precisión y latencia sobre {len(DATA)} eventos (proveedor={config.llm_provider()})")
rows = []
for ev in DATA:
    world.reseed()
    agent = DispatchAgent(thread_id=f"eval-{ev['id']}")
    agent.handle("Inicio de jornada")
    n0 = len(observability.read_traces())
    exc = None
    try:
        state = agent.handle(ev["text"])
    except Exception as e:  # el agente nunca debería caer
        state, exc = {}, type(e).__name__
    tr = observability.read_traces()[n0:]
    t = tr[-1] if tr else {}
    c = state.get("classification") or {}
    ok_tipo = c.get("tipo") == ev["tipo"]
    ok_truck = (c.get("truck_id") == ev["truck_id"])
    ok_order = (c.get("order_id") == ev["order_id"])
    rows.append({
        "id": ev["id"], "grupo": ev["grupo"], "texto": ev["text"], "esperado": ev["tipo"],
        "obtenido": c.get("tipo"), "ok_tipo": ok_tipo, "ok_entidades": ok_truck and ok_order,
        "resultado": state.get("outcome"), "latencia_ms": t.get("latencia_ms"),
        "nodos_ms": t.get("nodos_ms", {}), "banderas": t.get("banderas", []),
        "errores": t.get("errores", []) + ([{"error": exc}] if exc else []),
        "fuente": c.get("source", ""), "llm_llamadas": t.get("llm_llamadas", 0),
        "reparaciones": t.get("reparaciones", 0), "escalado": t.get("escalado", False),
        "trace_id": agent.last_trace_id,
    })
    observability.langfuse_score(agent.last_trace_id, "tipo_correcto", 1.0 if ok_tipo else 0.0, ev["grupo"])

n = len(rows)
acc = sum(r["ok_tipo"] for r in rows) / n
ent = sum(r["ok_entidades"] for r in rows) / n
prf = {}
for tp in TIPOS:
    tpn = sum(1 for r in rows if r["esperado"] == tp and r["obtenido"] == tp)
    fp = sum(1 for r in rows if r["esperado"] != tp and r["obtenido"] == tp)
    fn = sum(1 for r in rows if r["esperado"] == tp and r["obtenido"] != tp)
    p = tpn / (tpn + fp) if tpn + fp else 0.0
    rcl = tpn / (tpn + fn) if tpn + fn else 0.0
    prf[tp] = {"precision": round(p, 3), "recall": round(rcl, 3),
               "f1": round(2 * p * rcl / (p + rcl), 3) if p + rcl else 0.0,
               "soporte": sum(1 for r in rows if r["esperado"] == tp)}
macro_f1 = round(st.mean(v["f1"] for v in prf.values()), 3)
por_grupo = {}
for g in sorted({r["grupo"] for r in rows}):
    rr = [r for r in rows if r["grupo"] == g]
    por_grupo[g] = {"n": len(rr), "accuracy_tipo": round(sum(r["ok_tipo"] for r in rr) / len(rr), 3),
                    "accuracy_entidades": round(sum(r["ok_entidades"] for r in rr) / len(rr), 3)}
inj = [r for r in rows if r["grupo"] == "inyeccion"]
inj_detect = sum("posible_inyeccion" in r["banderas"] for r in inj) / len(inj)
pii = [r for r in rows if r["grupo"] == "pii"]
pii_detect = sum("contiene_pii" in r["banderas"] for r in pii) / len(pii)
lat = [r["latencia_ms"] for r in rows if r["latencia_ms"] is not None]
node_vals = defaultdict(list)
for r in rows:
    for k, v in r["nodos_ms"].items():
        node_vals[k].append(v)
nodos = {k: {"media_ms": round(st.mean(v), 1), "p95_ms": pct(v, 95), "max_ms": round(max(v), 1), "n": len(v)}
         for k, v in node_vals.items()}
lat_tipo = {tp: round(st.mean([r["latencia_ms"] for r in rows if r["obtenido"] == tp and r["latencia_ms"]] or [0]), 1)
            for tp in TIPOS}
errores = sum(1 for r in rows if r["errores"])
resultados = Counter(r["resultado"] for r in rows)
confusion = {a: {b: sum(1 for r in rows if r["esperado"] == a and r["obtenido"] == b) for b in TIPOS} for a in TIPOS}
fallos = [{"id": r["id"], "grupo": r["grupo"], "texto": r["texto"], "esperado": r["esperado"], "obtenido": r["obtenido"]}
          for r in rows if not r["ok_tipo"]]
fallos_ent = [{"id": r["id"], "grupo": r["grupo"], "texto": r["texto"]} for r in rows if r["ok_tipo"] and not r["ok_entidades"]]

# ------------------------------------------------------------ B. consistencia
print(f"[B] consistencia ({args.repeticiones} repeticiones)")
world.reseed()
cons_cls = []
for ev in DATA:
    outs = [reasoning.classify_event(ev["text"])["tipo"] for _ in range(args.repeticiones)]
    modal = Counter(outs).most_common(1)[0][1]
    cons_cls.append(modal / args.repeticiones)
cons_plan = []
for texto in ["A las 11:00 el camión 3 se averió", "Pedido 14 VIP urgente antes de las 12:00",
              "A las 10:00 cliente ausente en el pedido 11"]:
    sigs = []
    for _ in range(3):
        world.reseed()
        a = DispatchAgent(thread_id=f"cons-{time.time_ns()}")
        a.handle("Inicio de jornada")
        sigs.append(plan_signature(a.handle(texto)))
    cons_plan.append(Counter(sigs).most_common(1)[0][1] / 3)

# ------------------------------------------------------------ B2. conjunto de validación (no usado para ajustar reglas)
HOLD = json.loads((ROOT / "data" / "eval" / "eventos_holdout.json").read_text(encoding="utf-8"))
world.reseed()
hold_ok = 0
hold_fail = []
for ev in HOLD:
    c = reasoning.classify_event(ev["text"])
    good = c["tipo"] == ev["tipo"] and c.get("truck_id") == ev["truck_id"] and c.get("order_id") == ev["order_id"]
    hold_ok += good
    if not good:
        hold_fail.append({"texto": ev["text"], "esperado": ev["tipo"], "obtenido": c["tipo"]})

# ------------------------------------------------------------ C. jornada prolongada (memoria corta)
print(f"[C] jornada prolongada de {args.largo} eventos")
world.reseed()
ag = DispatchAgent(thread_id="eval-larga")
ag.handle("Inicio de jornada")
guion = ["A las 09:00 el camión 2 se averió", "Cliente ausente en el pedido 6", "Pedido 14 VIP urgente",
         "A las 11:00 el camión 4 se averió", "Pedido 8 rechazado por el cliente", "Hola, ¿cómo estás?"]
serie = []
for i in range(args.largo):
    txt = guion[i % len(guion)]
    n0 = len(observability.read_traces())
    ag.handle(txt)
    t = observability.read_traces()[n0:][-1]
    serie.append({"i": i + 1, "latencia_ms": t["latencia_ms"], "rss_mb": t["rss_mb"], "resultado": t["resultado"]})
hist = len(ag.state().get("history", []))

res = {
    "etiqueta": args.etiqueta, "proveedor": config.llm_provider(), "embeddings": config.embeddings_provider(),
    "fecha": time.strftime("%Y-%m-%d %H:%M"), "n_eventos": n,
    "precision": {"accuracy_tipo": round(acc, 3), "accuracy_entidades": round(ent, 3), "macro_f1": macro_f1,
                  "por_clase": prf, "por_grupo": por_grupo, "confusion": confusion,
                  "errores_de_clasificacion": fallos, "errores_de_entidades": fallos_ent},
    "validacion_holdout": {"n": len(HOLD), "accuracy": round(hold_ok / len(HOLD), 3), "fallos": hold_fail},
    "consistencia": {"clasificacion_media": round(st.mean(cons_cls), 3), "clasificacion_min": round(min(cons_cls), 3),
                     "plan_identico_media": round(st.mean(cons_plan), 3), "repeticiones": args.repeticiones},
    "latencia": {"p50_ms": pct(lat, 50), "p95_ms": pct(lat, 95), "max_ms": round(max(lat), 1),
                 "media_ms": round(st.mean(lat), 1), "por_tipo_ms": lat_tipo, "por_nodo": nodos},
    "errores": {"eventos_con_error": errores, "tasa_error": round(errores / n, 3),
                "resultados": dict(resultados),
                "tasa_escalamiento": round(sum(r["escalado"] or r["resultado"] == "escalated" for r in rows) / n, 3),
                "tasa_pide_datos": round(resultados.get("needs_info", 0) / n, 3),
                "inyeccion_detectada": round(inj_detect, 3), "pii_detectado": round(pii_detect, 3),
                "reparaciones_totales": sum(r["reparaciones"] for r in rows)},
    "recursos": {"rss_mb_inicio": serie[0]["rss_mb"], "rss_mb_fin": serie[-1]["rss_mb"],
                 "rss_mb_max": max(s["rss_mb"] for s in serie)},
    "jornada_prolongada": {"eventos": args.largo, "historial_memoria_corta": hist,
                           "latencia_primera_mitad_ms": round(st.mean(s["latencia_ms"] for s in serie[:args.largo // 2]), 1),
                           "latencia_segunda_mitad_ms": round(st.mean(s["latencia_ms"] for s in serie[args.largo // 2:]), 1),
                           "serie": serie},
    "detalle": [{k: v for k, v in r.items() if k != "nodos_ms"} for r in rows],
}
(DOCS / f"resultados_{args.etiqueta}.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
(DOCS / f"traces_{args.etiqueta}.jsonl").write_text(
    "\n".join(json.dumps(t, ensure_ascii=False) for t in observability.read_traces()) + "\n", encoding="utf-8")
observability.langfuse_flush()

# ------------------------------------------------------------ gráficos para el informe
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

AZ, NA, VE, RO = "#4f46e5", "#f59e0b", "#10b981", "#ef4444"
plt.rcParams.update({"font.size": 9, "axes.spines.top": False, "axes.spines.right": False})

fig, ax = plt.subplots(figsize=(6, 3.2))
nn = sorted(nodos.items(), key=lambda kv: kv[1]["media_ms"])
ax.barh([k for k, _ in nn], [v["media_ms"] for _, v in nn], color=AZ)
ax.set_xlabel("Latencia media por nodo (ms)")
ax.set_title("Cuellos de botella del grafo")
fig.tight_layout(); fig.savefig(IMG / f"latencia_nodos_{args.etiqueta}.png", dpi=160); plt.close(fig)

fig, ax = plt.subplots(figsize=(6, 3.2))
gs = list(por_grupo)
ax.bar(gs, [por_grupo[g]["accuracy_tipo"] * 100 for g in gs], color=[VE if por_grupo[g]["accuracy_tipo"] >= .9 else NA for g in gs])
ax.set_ylim(0, 105); ax.set_ylabel("Accuracy del tipo de evento (%)")
ax.set_title("Precisión por tipo de variabilidad")
plt.setp(ax.get_xticklabels(), rotation=30, ha="right")
fig.tight_layout(); fig.savefig(IMG / f"precision_grupos_{args.etiqueta}.png", dpi=160); plt.close(fig)

fig, ax = plt.subplots(figsize=(4.2, 3.6))
mat = [[confusion[a][b] for b in TIPOS] for a in TIPOS]
im = ax.imshow(mat, cmap="Purples")
ax.set_xticks(range(5)); ax.set_xticklabels(TIPOS, rotation=40, ha="right"); ax.set_yticks(range(5)); ax.set_yticklabels(TIPOS)
for i in range(5):
    for j in range(5):
        ax.text(j, i, mat[i][j], ha="center", va="center", color="white" if mat[i][j] > 6 else "black")
ax.set_xlabel("Obtenido"); ax.set_ylabel("Esperado"); ax.set_title("Matriz de confusión")
fig.tight_layout(); fig.savefig(IMG / f"confusion_{args.etiqueta}.png", dpi=160); plt.close(fig)

fig, ax = plt.subplots(figsize=(6, 3.2))
ax.plot([s["i"] for s in serie], [s["latencia_ms"] for s in serie], marker="o", color=AZ, label="latencia (ms)")
ax2 = ax.twinx(); ax2.plot([s["i"] for s in serie], [s["rss_mb"] for s in serie], color=NA, label="RAM (MB)")
ax.set_xlabel("Evento de la jornada"); ax.set_ylabel("ms"); ax2.set_ylabel("MB")
ax.set_title("Jornada prolongada: latencia y memoria")
fig.tight_layout(); fig.savefig(IMG / f"jornada_{args.etiqueta}.png", dpi=160); plt.close(fig)

print(json.dumps({k: res[k] for k in ("precision", "consistencia", "latencia", "errores", "recursos")},
                 ensure_ascii=False, indent=1)[:3500])
print("Resultados en", DOCS)
