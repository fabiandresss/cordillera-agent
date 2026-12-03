"""Fuente de datos EXTERNA del RAG: clima actual (Open-Meteo, gratuita y sin clave).

El flujo RAG del agente combina dos tipos de fuentes:
  * internas  → incidentes pasados (ChromaDB) y políticas de la empresa (data/politicas/*.md)
  * externas  → clima en tiempo real (esta herramienta) + tráfico por franja (data/traffic.json)
Si la API externa falla o no hay red, se usa la última lectura guardada (data/external_cache.json)
y se avisa en el log: el agente nunca se detiene por una fuente externa.
Se activa con EXTERNAL_RAG=1 (apagada por defecto para que las pruebas no dependan de la red).
"""
import json
import logging
import os

import httpx

from .. import config

log = logging.getLogger("cordillera.external")
URL = ("https://api.open-meteo.com/v1/forecast?latitude=-33.45&longitude=-70.66"
       "&current=temperature_2m,precipitation,wind_speed_10m&timezone=America%2FSantiago")
CACHE = config.ROOT / "data" / "external_cache.json"


def enabled() -> bool:
    return os.getenv("EXTERNAL_RAG", "0") == "1"


def get_weather() -> dict:
    """Devuelve {'temp_c','rain_mm','wind_kmh','source','risk'}; risk: bajo | medio | alto."""
    try:
        cur = httpx.get(URL, timeout=4).raise_for_status().json()["current"]
        out = {"temp_c": cur["temperature_2m"], "rain_mm": cur["precipitation"],
               "wind_kmh": cur["wind_speed_10m"], "source": "open-meteo (en vivo)"}
        CACHE.write_text(json.dumps(out), encoding="utf-8")
    except Exception as e:
        log.info("Clima externo no disponible (%s): se usa la última lectura guardada", type(e).__name__)
        out = (json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists()
               else {"temp_c": 20.0, "rain_mm": 0.0, "wind_kmh": 10.0})
        out["source"] = "caché local (sin conexión)"
    out["risk"] = "alto" if out["rain_mm"] >= 2 or out["wind_kmh"] >= 50 else \
                  "medio" if out["rain_mm"] > 0 or out["wind_kmh"] >= 30 else "bajo"
    return out
