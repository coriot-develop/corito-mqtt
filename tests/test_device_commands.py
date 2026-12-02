import json
from types import SimpleNamespace
from uuid import uuid4

from app.db.session import SessionLocal
from app.orm.aplicacion import Aplicacion
from app.orm.comando_dispositivo import ComandoDispositivo
from app.orm.dispositivo import Dispositivo
from app.orm.temporizador_dispositivo import TemporizadorDispositivo
from app.services.device_commands import (
    CommandPublisher,
    crear_comando,
    procesar_confirmacion,
)
from app.services.mqtt_influx import MqttConsumer, TelemetryPipeline
from app.services.telemetry_store import TelemetryStore


class FakePublishInfo:
    def wait_for_publish(self, timeout):
        return None

    def is_published(self):
        return True


class FakeMqttClient:
    def __init__(self):
        self.calls = []

    def publish(self, topic, payload, qos, retain):
        self.calls.append((topic, json.loads(payload), qos, retain))
        return FakePublishInfo()


def test_comando_upsert_publicacion_y_confirmacion():
    application_id = uuid4()
    device_id = uuid4()
    timer_id = uuid4()
    application_code = f"commands-{uuid4()}"
    with SessionLocal() as db:
        db.add(
            Aplicacion(
                id_aplicacion=application_id,
                codigo_aplicacion=application_code,
                nombre="Commands test",
                timezone="America/Bogota",
                estado=True,
            )
        )
        db.add(
            Dispositivo(
                id_dispositivo=device_id,
                id_aplicacion=application_id,
                codigo_dispositivo="PUMP-01",
                nombre="Pump",
                tipo_dispositivo="ACTUADOR",
                estado=True,
            )
        )
        timer = TemporizadorDispositivo(
            id_temporizador=timer_id,
            id_dispositivo=device_id,
            nombre="Morning",
            hora_inicio=__import__("datetime").time(6, 0),
            duracion_segundos=600,
            interval_seconds=7200,
            dias_semana=[1, 2, 3, 4, 5],
            activo=True,
        )
        db.add(timer)
        db.flush()
        command = crear_comando(db, timer, "upsert")
        command_id = command.command_id
        db.commit()

    publisher = CommandPublisher()
    fake_client = FakeMqttClient()
    publisher.client = fake_client
    try:
        publisher.process_pending()
        assert len(fake_client.calls) == 1
        topic, payload, qos, retain = fake_client.calls[0]
        assert topic == f"coriot/{application_code}/commands"
        assert qos == 1
        assert retain is False
        assert payload == {
            "command_id": str(command_id),
            "action": "upsert",
            "timer_id": str(timer_id),
            "pump_code": "PUMP-01",
            "enabled": True,
            "start_time": "06:00",
            "interval_seconds": 7200,
            "duration_seconds": 600,
            "days_of_week": [1, 2, 3, 4, 5],
        }
        procesar_confirmacion(
            application_code,
            json.dumps(
                {
                    "protocol_version": 1,
                    "command_id": str(command_id),
                    "pump_code": "PUMP-01",
                    "status": "received",
                    "timestamp": 1786055944,
                }
            ).encode(),
        )
        with SessionLocal() as db:
            command = db.get(ComandoDispositivo, command_id)
            timer = db.get(TemporizadorDispositivo, timer_id)
            assert command.estado == "SENT"
            assert timer.estado_sincronizacion == "PENDING"
            # La confirmación APPLIED debe consolidar el valor enviado,
            # aunque el registro haya quedado temporalmente desalineado.
            timer.activo = False
            db.commit()
        procesar_confirmacion(
            application_code,
            json.dumps(
                {
                    "protocol_version": 1,
                    "command_id": str(command_id),
                    "pump_code": "PUMP-01",
                    "status": "applied",
                    "timestamp": 1786055945,
                }
            ).encode(),
        )
        with SessionLocal() as db:
            command = db.get(ComandoDispositivo, command_id)
            timer = db.get(TemporizadorDispositivo, timer_id)
            assert command.estado == "APPLIED"
            assert command.fecha_envio is not None
            assert command.fecha_confirmacion is not None
            assert timer.estado_sincronizacion == "SYNCED"
            assert timer.activo is True
            assert timer.fecha_sincronizacion is not None
    finally:
        with SessionLocal() as db:
            db.query(ComandoDispositivo).filter(
                ComandoDispositivo.command_id == command_id
            ).delete()
            db.query(TemporizadorDispositivo).filter(
                TemporizadorDispositivo.id_temporizador == timer_id
            ).delete()
            db.query(Dispositivo).filter(
                Dispositivo.id_dispositivo == device_id
            ).delete()
            db.query(Aplicacion).filter(
                Aplicacion.id_aplicacion == application_id
            ).delete()
            db.commit()


def test_consumidor_enruta_commands_y_command_response(tmp_path):
    pipeline = TelemetryPipeline(
        store=TelemetryStore(str(tmp_path / "routing.db")),
        writer=SimpleNamespace(close=lambda: None),
    )
    calls = []
    response_worker = SimpleNamespace(
        enqueue=lambda app, payload: calls.append((app, payload)) or True
    )
    publisher = SimpleNamespace()
    consumer = MqttConsumer(
        pipeline,
        response_worker=response_worker,
        command_publisher=publisher,
    )
    consumer.on_message(
        None,
        None,
        SimpleNamespace(topic="coriot/app/commands", payload=b"{}"),
    )
    assert pipeline.queue.qsize() == 0
    consumer.on_message(
        None,
        None,
        SimpleNamespace(topic="coriot/app/command-response", payload=b'{"ok":true}'),
    )
    assert calls == [("app", b'{"ok":true}')]
    assert pipeline.queue.qsize() == 0
