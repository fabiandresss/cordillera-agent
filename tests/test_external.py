from src.tools import external


def test_clima_sin_red_usa_cache(monkeypatch):
    def boom(*a, **k):
        raise ConnectionError("sin red")

    monkeypatch.setattr(external.httpx, "get", boom)
    w = external.get_weather()
    assert "caché" in w["source"] and w["risk"] in ("bajo", "medio", "alto")


def test_riesgo_alto_con_lluvia_fuerte(monkeypatch):
    class R:
        def raise_for_status(self):
            return self

        def json(self):
            return {"current": {"temperature_2m": 9, "precipitation": 5.0, "wind_speed_10m": 20}}

    monkeypatch.setattr(external.httpx, "get", lambda *a, **k: R())
    monkeypatch.setattr(external, "CACHE", external.CACHE.parent / "_t.json")
    assert external.get_weather()["risk"] == "alto"
    (external.CACHE).unlink(missing_ok=True)


def test_desactivada_por_defecto(monkeypatch):
    monkeypatch.delenv("EXTERNAL_RAG", raising=False)
    assert external.enabled() is False
