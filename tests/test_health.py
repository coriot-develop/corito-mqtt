from app.api.routes import health as health_route


def test_health_ok(monkeypatch):
    monkeypatch.setattr(
        health_route,
        "comprobar_dependencias",
        lambda: {
            "postgresql": {"status": "ok", "detail": "ok"},
            "influxdb": {"status": "ok", "detail": "ok"},
            "mqtt": {"status": "ok", "detail": "ok"},
        },
    )
    respuesta = health_route.health_check()
    assert respuesta["status"] == "ok"


def test_health_degraded_when_optional_dependency_fails(monkeypatch):
    monkeypatch.setattr(
        health_route,
        "comprobar_dependencias",
        lambda: {
            "postgresql": {"status": "ok", "detail": "ok"},
            "influxdb": {"status": "error", "detail": "offline"},
            "mqtt": {"status": "ok", "detail": "ok"},
        },
    )
    respuesta = health_route.health_check()
    assert respuesta["status"] == "degraded"


def test_health_unhealthy_when_postgresql_fails(monkeypatch):
    monkeypatch.setattr(
        health_route,
        "comprobar_dependencias",
        lambda: {
            "postgresql": {"status": "error", "detail": "offline"},
            "influxdb": {"status": "ok", "detail": "ok"},
            "mqtt": {"status": "ok", "detail": "ok"},
        },
    )
    respuesta = health_route.health_check()
    assert respuesta.status_code == 503
