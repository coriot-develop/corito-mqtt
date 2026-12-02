from datetime import datetime, timezone

from app.schemas.telemetria import HistoricoTelemetriaResponse, PuntoHistoricoResponse
from conftest import autenticar


def _params(datos, **overrides):
    values = {
        "id_aplicacion": str(datos.aplicacion.id_aplicacion),
        "id_dispositivo": str(datos.dispositivo.id_dispositivo),
        "variable": "water_ph",
        "range": "24h",
    }
    values.update(overrides)
    return values


def test_historico_requiere_autenticacion(contexto_http):
    cliente, _, datos = contexto_http

    response = cliente.get("/api/v1/telemetria/historico", params=_params(datos))

    assert response.status_code == 401


def test_historico_rechaza_dispositivo_de_otra_aplicacion(contexto_http):
    cliente, _, datos = contexto_http
    autenticar(cliente, datos.propietario.id_usuario)

    response = cliente.get(
        "/api/v1/telemetria/historico",
        params=_params(datos, id_dispositivo=str(datos.dispositivo_ajeno.id_dispositivo)),
    )

    assert response.status_code == 400
    assert "no pertenece" in response.json()["detail"]


def test_historico_devuelve_estructura_simple(contexto_http, monkeypatch):
    cliente, _, datos = contexto_http
    autenticar(cliente, datos.propietario.id_usuario)
    monkeypatch.setattr(
        "app.api.routes.telemetria.consultar_historico",
        lambda *args: HistoricoTelemetriaResponse(
            variable="water_ph",
            unit="pH",
            range="24h",
            points=[
                PuntoHistoricoResponse(
                    timestamp=datetime(2026, 8, 12, tzinfo=timezone.utc),
                    value=7.21,
                )
            ],
        ),
    )

    response = cliente.get("/api/v1/telemetria/historico", params=_params(datos))

    assert response.status_code == 200
    assert response.json()["points"][0]["value"] == 7.21


def test_historico_valida_rango_e_ids(contexto_http):
    cliente, _, datos = contexto_http
    autenticar(cliente, datos.propietario.id_usuario)

    bad_range = cliente.get(
        "/api/v1/telemetria/historico",
        params=_params(datos, range="90d"),
    )
    bad_id = cliente.get(
        "/api/v1/telemetria/historico",
        params=_params(datos, id_dispositivo="invalid"),
    )

    assert bad_range.status_code == 422
    assert bad_id.status_code == 422
