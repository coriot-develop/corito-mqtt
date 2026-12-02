from uuid import uuid4
from sqlalchemy import select

from conftest import autenticar
from app.orm.comando_dispositivo import ComandoDispositivo


def temporizador_valido() -> dict:
    return {
        "nombre": "Riego",
        "horaInicio": "08:30:00",
        "duracionSegundos": 60,
        "intervalSeconds": 7200,
        "diasSemana": [1, 3, 5],
        "activo": True,
    }


def test_autenticacion_y_usuario_propio(contexto_http):
    cliente, _, datos = contexto_http
    assert cliente.get("/api/v1/aplicaciones").status_code == 401
    autenticar(cliente, datos.propietario.id_usuario)
    assert cliente.get(f"/api/v1/usuarios/{datos.propietario.id_usuario}").status_code == 200
    assert cliente.get(f"/api/v1/usuarios/{datos.otro.id_usuario}").status_code == 403
    assert cliente.get(f"/api/v1/usuarios/{uuid4()}").status_code == 404
    assert cliente.get("/api/v1/usuarios/id-invalido").status_code == 422
    assert cliente.patch(
        f"/api/v1/usuarios/{datos.propietario.id_usuario}", json={"nombre": "Nombre nuevo"}
    ).status_code == 200
    assert cliente.patch(
        f"/api/v1/usuarios/{datos.otro.id_usuario}", json={"nombre": "Intrusión"}
    ).status_code == 403
    assert cliente.patch(
        f"/api/v1/usuarios/{datos.propietario.id_usuario}", json={}
    ).status_code == 422
    assert cliente.patch(
        f"/api/v1/usuarios/{datos.propietario.id_usuario}", json={"nombre": None}
    ).status_code == 422


def test_duplicados_de_usuario_y_aplicacion(contexto_http):
    cliente, _, datos = contexto_http
    autenticar(cliente, datos.propietario.id_usuario)
    respuesta = cliente.post(
        "/api/v1/usuarios",
        json={
            "nombre": "Duplicado", "usuario": datos.otro.correo,
            "password": "password-seguro", "estado": True,
        },
    )
    assert respuesta.status_code == 409
    assert "ya está registrado" in respuesta.json()["detail"]

    respuesta = cliente.post(
        "/api/v1/aplicaciones",
        json={
            "codigoAplicacion": datos.aplicacion.codigo_aplicacion,
            "nombre": "Duplicada", "estado": True,
        },
    )
    assert respuesta.status_code == 409
    assert "código de aplicación" in respuesta.json()["detail"]
    assert cliente.post("/api/v1/aplicaciones", json={}).status_code == 422
    creada_sin_codigo = cliente.post(
        "/api/v1/aplicaciones",
        json={"nombre": "Nueva", "estado": True},
    )
    assert creada_sin_codigo.status_code == 201
    assert creada_sin_codigo.json()["last_seen"] is None
    assert creada_sin_codigo.json()["status"] == "OFFLINE"
    codigo_generado = creada_sin_codigo.json()["codigoAplicacion"]
    assert len(codigo_generado) == 12
    assert all(character in "0123456789ABCDEF" for character in codigo_generado)
    listado = cliente.get("/api/v1/aplicaciones")
    assert listado.status_code == 200
    assert all({"idAplicacion", "nombre", "codigoAplicacion", "last_seen", "status"} <= set(item) for item in listado.json())
    assert cliente.post(
        "/api/v1/aplicaciones",
        json={"nombre": "Actividad falsificada", "last_seen": "2026-01-01T00:00:00Z"},
    ).status_code == 422


def test_dispositivos_y_temporizadores_respetan_acceso(contexto_http):
    cliente, db, datos = contexto_http
    autenticar(cliente, datos.propietario.id_usuario)
    assert cliente.get(
        f"/api/v1/aplicaciones/{datos.aplicacion.id_aplicacion}/dispositivos"
    ).status_code == 200
    assert cliente.get(
        f"/api/v1/aplicaciones/{datos.aplicacion_ajena.id_aplicacion}/dispositivos"
    ).status_code == 403
    assert cliente.get(f"/api/v1/aplicaciones/{uuid4()}/dispositivos").status_code == 404
    assert cliente.get("/api/v1/aplicaciones/no-uuid/dispositivos").status_code == 422
    assert cliente.patch(
        f"/api/v1/dispositivos/{datos.dispositivo_ajeno.id_dispositivo}",
        json={"nombre": "No permitido"},
    ).status_code == 403
    assert cliente.patch(
        f"/api/v1/dispositivos/{datos.dispositivo.id_dispositivo}",
        json={"nombre": "Nombre actualizado"},
    ).status_code == 200

    creada = cliente.post(
        f"/api/v1/dispositivos/{datos.dispositivo.id_dispositivo}/temporizadores",
        json=temporizador_valido(),
    )
    assert creada.status_code == 201
    id_temporizador = creada.json()["idTemporizador"]
    assert creada.json()["intervalSeconds"] == 7200
    assert cliente.patch(
        f"/api/v1/dispositivos/{datos.dispositivo.id_dispositivo}/temporizadores/{id_temporizador}",
        json={"duracionSegundos": 120},
    ).status_code == 200
    assert cliente.post(
        f"/api/v1/dispositivos/{datos.dispositivo.id_dispositivo}/temporizadores",
        json={},
    ).status_code == 422
    sin_repeticion = temporizador_valido() | {"intervalSeconds": 0}
    respuesta_sin_repeticion = cliente.post(
        f"/api/v1/dispositivos/{datos.dispositivo.id_dispositivo}/temporizadores",
        json=sin_repeticion,
    )
    assert respuesta_sin_repeticion.status_code == 201
    assert respuesta_sin_repeticion.json()["intervalSeconds"] is None
    assert cliente.post(
        f"/api/v1/dispositivos/{datos.dispositivo.id_dispositivo}/temporizadores",
        json=temporizador_valido() | {"intervalSeconds": -60},
    ).status_code == 422
    assert cliente.get(
        f"/api/v1/dispositivos/{datos.dispositivo_ajeno.id_dispositivo}/temporizadores"
    ).status_code == 403
    assert cliente.get(f"/api/v1/dispositivos/{uuid4()}/temporizadores").status_code == 404
    assert cliente.delete(
        f"/api/v1/dispositivos/{datos.dispositivo.id_dispositivo}/temporizadores/{id_temporizador}"
    ).status_code == 204
    comando_delete = db.scalar(
        select(ComandoDispositivo)
        .where(ComandoDispositivo.payload["action"].astext == "delete")
        .order_by(ComandoDispositivo.fecha_creacion.desc())
        .limit(1)
    )
    assert comando_delete is not None
    assert comando_delete.payload["pump_code"] == datos.dispositivo.codigo_dispositivo
    assert comando_delete.id_temporizador is None


def test_temporizador_solo_admite_actuadores(contexto_http):
    cliente, _, datos = contexto_http
    autenticar(cliente, datos.propietario.id_usuario)
    actualizado = cliente.patch(
        f"/api/v1/dispositivos/{datos.dispositivo.id_dispositivo}",
        json={"tipoDispositivo": "SENSOR"},
    )
    assert actualizado.status_code == 200
    assert actualizado.json()["tipoDispositivo"] == "SENSOR"
    respuesta = cliente.post(
        f"/api/v1/dispositivos/{datos.dispositivo.id_dispositivo}/temporizadores",
        json=temporizador_valido(),
    )
    assert respuesta.status_code == 409
    assert "ACTUADORES" in respuesta.json()["detail"]


def test_crear_actuador_en_aplicacion(contexto_http):
    cliente, _, datos = contexto_http
    autenticar(cliente, datos.propietario.id_usuario)
    ruta = f"/api/v1/aplicaciones/{datos.aplicacion.id_aplicacion}/dispositivos"
    payload = {
        "codigoDispositivo": "relay-001",
        "nombre": "Válvula principal",
        "estado": True,
    }
    creado = cliente.post(ruta, json=payload)
    assert creado.status_code == 201
    assert creado.json()["tipoDispositivo"] == "ACTUADOR"
    assert creado.json()["codigoDispositivo"] == "relay-001"
    assert creado.json()["last_seen"] is None
    assert creado.json()["status"] == "OFFLINE"
    assert cliente.post(ruta, json=payload).status_code == 409
    assert cliente.post(
        f"/api/v1/aplicaciones/{datos.aplicacion_ajena.id_aplicacion}/dispositivos",
        json={**payload, "codigoDispositivo": "sin-acceso"},
    ).status_code == 403
    assert cliente.post(ruta, json={}).status_code == 422
    assert cliente.post(
        ruta,
        json={**payload, "codigoDispositivo": "fake-seen", "last_seen": "2026-08-11T00:00:00Z"},
    ).status_code == 422

    sensor = cliente.post(
        ruta,
        json={
            "codigoDispositivo": "sensor-manual-001",
            "nombre": "Sensor manual",
            "tipoDispositivo": "SENSOR",
            "estado": True,
        },
    )
    assert sensor.status_code == 201
    assert sensor.json()["tipoDispositivo"] == "SENSOR"
    sensor_id = sensor.json()["idDispositivo"]
    assert cliente.delete(f"/api/v1/dispositivos/{sensor_id}").status_code == 204
    assert all(
        item["idDispositivo"] != sensor_id
        for item in cliente.get(ruta).json()
    )
    assert cliente.delete(
        f"/api/v1/dispositivos/{datos.dispositivo_ajeno.id_dispositivo}"
    ).status_code == 403
    assert cliente.delete("/api/v1/dispositivos/id-invalido").status_code == 422


def test_dashboard_rechaza_dispositivos_inexistentes_e_incompatibles(contexto_http):
    cliente, _, datos = contexto_http
    autenticar(cliente, datos.propietario.id_usuario)
    assert cliente.post(
        "/api/v1/dashboards",
        json={"id_aplicacion": str(uuid4()), "nombre": "Sin aplicación"},
    ).status_code == 404
    assert cliente.post(
        "/api/v1/dashboards",
        json={
            "id_aplicacion": str(datos.aplicacion_ajena.id_aplicacion),
            "nombre": "Aplicación ajena",
        },
    ).status_code == 403
    creado = cliente.post(
        "/api/v1/dashboards",
        json={
            "id_aplicacion": str(datos.aplicacion.id_aplicacion),
            "nombre": "Dashboard nuevo",
            "configuracion": {
                "dispositivos": [
                    {
                        "id_dispositivo": str(datos.dispositivo.id_dispositivo),
                        "orden": 1,
                    }
                ],
                "cards": [
                    {
                        "id_dispositivo": str(datos.dispositivo.id_dispositivo),
                        "titulo": "Estado",
                        "variable": "status",
                        "configuracion": {"icon": "sensors"},
                        "ancho": 2,
                        "alto": 1,
                    }
                ],
                "charts": [],
                "map": [],
                "visual": {"columns": 12},
            },
        },
    )
    assert creado.status_code == 201
    dashboard = creado.json()
    assert dashboard["configuracion"]["visual"] == {"columns": 12}
    id_dashboard = dashboard["id_dashboard"]
    detalle = cliente.get(f"/api/v1/dashboards/{id_dashboard}")
    assert detalle.status_code == 200
    assert detalle.json()["configuracion"] == dashboard["configuracion"]
    assert cliente.patch(
        f"/api/v1/dashboards/{id_dashboard}", json={"nombre": "Dashboard editado"}
    ).json()["nombre"] == "Dashboard editado"

    inexistente = cliente.post(
        "/api/v1/dashboards",
        json={
            "id_aplicacion": str(datos.aplicacion.id_aplicacion),
            "nombre": "Dispositivo inexistente",
            "configuracion": {
                "dispositivos": [{"id_dispositivo": str(uuid4())}]
            },
        },
    )
    assert inexistente.status_code == 404
    respuesta = cliente.post(
        "/api/v1/dashboards",
        json={
            "id_aplicacion": str(datos.aplicacion.id_aplicacion),
            "nombre": "Dispositivo incompatible",
            "configuracion": {
                "dispositivos": [
                    {"id_dispositivo": str(datos.dispositivo_ajeno.id_dispositivo)}
                ]
            },
        },
    )
    assert respuesta.status_code == 400
    assert "no pertenecen" in respuesta.json()["detail"]
    assert cliente.post(
        "/api/v1/dashboards",
        json={
            "id_aplicacion": str(datos.aplicacion.id_aplicacion),
            "nombre": "Configuración inválida",
            "configuracion": {"unknown": []},
        },
    ).status_code == 422
    assert cliente.delete(
        f"/api/v1/dashboards/{id_dashboard}"
    ).status_code == 204


def test_componentes_validan_dashboard_y_dispositivo(contexto_http):
    cliente, _, datos = contexto_http
    autenticar(cliente, datos.propietario.id_usuario)
    assert cliente.get(
        f"/api/v1/dashboards/{datos.dashboard_ajeno.id_dashboard}"
    ).status_code == 403
    assert cliente.get(f"/api/v1/dashboards/{uuid4()}").status_code == 404
    assert cliente.get("/api/v1/dashboards/id-invalido").status_code == 422
    assert cliente.get(
        f"/api/v1/dashboards/{datos.dashboard.id_dashboard}/componentes"
    ).status_code == 404


def test_eliminacion_de_usuario_restringida_y_valida(contexto_http):
    cliente, _, datos = contexto_http
    autenticar(cliente, datos.propietario.id_usuario)
    respuesta = cliente.delete(f"/api/v1/usuarios/{datos.propietario.id_usuario}")
    assert respuesta.status_code == 409
    assert "dashboards" in respuesta.json()["detail"]
    assert cliente.delete(f"/api/v1/usuarios/{datos.otro.id_usuario}").status_code == 403

    autenticar(cliente, datos.libre.id_usuario)
    assert cliente.delete(f"/api/v1/usuarios/{datos.libre.id_usuario}").status_code == 204


def test_variables_medidas_exigen_sesion_y_acceso(contexto_http, monkeypatch):
    cliente, _, datos = contexto_http
    ruta = f"/api/v1/aplicaciones/{datos.aplicacion.id_aplicacion}/variables"
    assert cliente.get(ruta).status_code == 401

    consultadas = []

    def consulta_simulada(codigo_aplicacion, dispositivos):
        consultadas.append((codigo_aplicacion, list(dispositivos)))
        return [
            {
                "id_dispositivo": datos.dispositivo.id_dispositivo,
                "codigo_dispositivo": datos.dispositivo.codigo_dispositivo,
                "nombre_dispositivo": datos.dispositivo.nombre,
                "variable": "water_ph",
                "valor": 7.21,
                "fecha_medicion": "2026-08-11T23:05:09Z",
                "tipo_datos": "agua_calidad",
            }
        ]

    monkeypatch.setattr(
        "app.api.routes.aplicaciones.consultar_variables_aplicacion",
        consulta_simulada,
    )
    autenticar(cliente, datos.propietario.id_usuario)
    respuesta = cliente.get(ruta)
    assert respuesta.status_code == 200
    assert respuesta.json()[0]["variable"] == "water_ph"
    assert respuesta.json()[0]["valor"] == 7.21
    assert consultadas[0][0] == datos.aplicacion.codigo_aplicacion

    assert cliente.get(
        f"/api/v1/aplicaciones/{datos.aplicacion_ajena.id_aplicacion}/variables"
    ).status_code == 403
    assert cliente.get(f"/api/v1/aplicaciones/{uuid4()}/variables").status_code == 404
    assert cliente.get("/api/v1/aplicaciones/id-invalido/variables").status_code == 422
