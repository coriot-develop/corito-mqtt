from datetime import datetime, timedelta, timezone

from app.services.application_status import calcular_estado_aplicacion
from app.services.device_status import calcular_estado_dispositivo


def test_estado_aplicacion_se_calcula_desde_last_seen(monkeypatch):
    now = datetime(2026, 8, 11, 12, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(
        "app.services.application_status.settings.application_online_threshold_seconds",
        360,
    )
    assert calcular_estado_aplicacion(None, now=now) == "OFFLINE"
    assert calcular_estado_aplicacion(now - timedelta(seconds=360), now=now) == "ONLINE"
    assert calcular_estado_aplicacion(now - timedelta(seconds=361), now=now) == "OFFLINE"


def test_estado_dispositivo_usa_su_propio_last_seen(monkeypatch):
    now = datetime(2026, 8, 11, 12, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(
        "app.services.device_status.settings.device_online_threshold_seconds",
        360,
    )
    assert calcular_estado_dispositivo(None, now=now) == "OFFLINE"
    assert calcular_estado_dispositivo(
        now - timedelta(seconds=120), now=now
    ) == "ONLINE"
    assert calcular_estado_dispositivo(
        now - timedelta(seconds=361), now=now
    ) == "OFFLINE"
