import json
import threading
import time
from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

from app.db.session import SessionLocal
from app.orm.aplicacion import Aplicacion
from app.orm.dispositivo import Dispositivo
from app.services.healthcheck_mqtt_influx import evaluate
from app.services.mqtt_influx import (
    MqttConsumer,
    RawMessage,
    TelemetryPipeline,
    normalizar_timestamp_ns,
    normalizar_campos,
    preparar_mensaje,
    validar_o_crear_dispositivo,
)
from app.services.telemetry_store import TelemetryStore


class FakeWriter:
    def __init__(self, failures: int = 0, delay: float = 0):
        self.failures = failures
        self.delay = delay
        self.calls = 0

    def write(self, message, device, fields):
        self.calls += 1
        if self.delay:
            time.sleep(self.delay)
        if self.calls <= self.failures:
            raise TimeoutError("InfluxDB no disponible")

    def close(self):
        pass


class FakeEventPublisher:
    def __init__(self, succeeds: bool = True):
        self.succeeds = succeeds
        self.events = []

    def publish(self, event):
        self.events.append(event)
        return self.succeeds

    def close(self):
        pass


def raw(counter: int = 1, value=20) -> RawMessage:
    return RawMessage(
        "coriot/terraza/agua_calidad",
        json.dumps(
            {
                "protocol_version": 1,
                "boot_id": 0,
                "message_counter": counter,
                "device_code": "sensor-1",
                "timestamp": 1_700_000_000 + counter,
                "measurements": {"temperature": value},
            }
        ).encode(),
        1_700_000_000_000_000_000 + counter,
    )


def pipeline(
    tmp_path,
    writer=None,
    queue_size=10,
    retries=3,
    event_publisher=None,
):
    return TelemetryPipeline(
        store=TelemetryStore(str(tmp_path / "pending.db")),
        writer=writer or FakeWriter(),
        event_publisher=event_publisher or FakeEventPublisher(),
        device_resolver=lambda *_: SimpleNamespace(
            id_dispositivo=uuid4(), id_aplicacion=uuid4()
        ),
        queue_size=queue_size,
        retries=retries,
        retry_base=0,
    )


def test_callback_no_espera_un_writer_lento(tmp_path):
    service = pipeline(tmp_path, writer=FakeWriter(delay=0.5))
    consumer = MqttConsumer(service)
    message = SimpleNamespace(topic=raw().topic, payload=raw().payload)
    started = time.monotonic()
    consumer.on_message(None, None, message)
    elapsed = time.monotonic() - started
    assert elapsed < 0.1
    assert service.queue.qsize() == 1


def test_cola_llena_persiste_overflow(tmp_path):
    service = pipeline(tmp_path, queue_size=1)
    assert service.enqueue(raw(1)) is True
    assert service.enqueue(raw(2)) is False
    assert service.queue.qsize() == 1
    assert service.store.pending_count() == 1
    assert service.metrics.counters["queue_full"] == 1


def test_payload_duplicado_se_escribe_una_vez(tmp_path):
    writer = FakeWriter()
    service = pipeline(tmp_path, writer=writer)
    message = raw()
    service.process(message)
    service.process(message)
    assert writer.calls == 1
    assert service.metrics.counters["processed"] == 1
    assert service.metrics.counters["duplicates"] == 1


def test_publica_evento_redis_despues_de_influx(tmp_path):
    publisher = FakeEventPublisher()
    service = pipeline(tmp_path, event_publisher=publisher)
    service.process(raw())
    assert len(publisher.events) == 1
    event = publisher.events[0]
    assert event.device_code == "sensor-1"
    assert event.tipo_datos == "agua_calidad"
    assert event.measurements == {"temperature": 20.0}


def test_fallo_redis_no_reprocesa_telemetria(tmp_path):
    publisher = FakeEventPublisher(succeeds=False)
    service = pipeline(tmp_path, event_publisher=publisher)
    message = raw()
    service.process(message)
    assert service.store.is_processed(preparar_mensaje(message).message_id)
    assert service.metrics.counters["processed"] == 1
    assert service.metrics.counters["redis_errors"] == 1
    assert service.store.pending_count() == 0


def test_influx_caido_persiste_y_recupera(tmp_path):
    writer = FakeWriter(failures=2)
    service = pipeline(tmp_path, writer=writer, retries=2)
    message = raw()
    service.process(message)
    assert writer.calls == 2
    assert service.store.pending_count() == 1
    assert service.metrics.counters["retries"] == 1

    writer.failures = 0
    message_id = preparar_mensaje(message).message_id
    service.store.release_pending(message_id, 0)
    pending = service.store.claim_pending(1, 10)[0]
    service.process(
        RawMessage(pending.topic, pending.payload, pending.received_ns, pending.spool_id)
    )
    assert service.store.pending_count() == 0
    assert service.store.is_processed(message_id)


def test_cambio_incompatible_de_tipo_se_rechaza(tmp_path):
    store = TelemetryStore(str(tmp_path / "types.db"))
    _, numeric_types = normalizar_campos({"measurements": {"temperature": 1}})
    _, decimal_types = normalizar_campos({"measurements": {"temperature": 1.5}})
    _, string_types = normalizar_campos({"measurements": {"temperature": "hot"}})
    assert store.validate_field_types("telemetry", numeric_types) == []
    assert store.validate_field_types("telemetry", decimal_types) == []
    assert store.validate_field_types("telemetry", string_types) == [
        "temperature: esperado float, recibido string"
    ]


def test_payload_legacy_device_code_camel_case_se_rechaza():
    message = raw()
    payload = json.loads(message.payload)
    payload["deviceCode"] = payload.pop("device_code")
    legacy = RawMessage(message.topic, json.dumps(payload).encode(), message.received_ns)
    try:
        preparar_mensaje(legacy)
    except ValueError as error:
        assert "device_code" in str(error)
    else:
        raise AssertionError("deviceCode no debe aceptarse en el protocolo MQTT")


def test_preparar_mensaje_usa_device_code_snake_case():
    message = preparar_mensaje(raw())
    assert message.device_code == "sensor-1"
    assert message.timestamp_source == "device"


def test_timestamp_futuro_usa_hora_de_recepcion():
    received_ns = 1_700_000_000_000_000_000
    timestamp_ns, source = normalizar_timestamp_ns(
        1_700_018_000,
        received_ns,
        max_future_skew_seconds=300,
    )
    assert timestamp_ns == received_ns
    assert source == "received_at"


def test_timestamp_valido_y_timestamp_pasado_se_conservan():
    received_ns = 1_700_000_000_000_000_000
    valid_ns, valid_source = normalizar_timestamp_ns(
        1_700_000_120,
        received_ns,
        max_future_skew_seconds=300,
    )
    past_ns, past_source = normalizar_timestamp_ns(
        1_699_000_000,
        received_ns,
        max_future_skew_seconds=300,
    )
    assert valid_ns == 1_700_000_120_000_000_000
    assert valid_source == "device"
    assert past_ns == 1_699_000_000_000_000_000
    assert past_source == "device"


def test_dispositivo_se_registra_desde_device_code():
    application_code = f"snake-case-{uuid4()}"
    application_id = uuid4()
    with SessionLocal() as db:
        db.add(
            Aplicacion(
                id_aplicacion=application_id,
                codigo_aplicacion=application_code,
                nombre="Snake case protocol test",
                estado=True,
            )
        )
        db.commit()

    payload = json.loads(raw().payload)
    mqtt_message = RawMessage(
        f"coriot/{application_code}/agua_calidad",
        json.dumps(payload).encode(),
        raw().received_ns,
    )
    try:
        message = preparar_mensaje(mqtt_message)
        device = validar_o_crear_dispositivo(
            message.codigo_aplicacion,
            message.device_code,
            datetime.fromtimestamp(message.raw.received_ns / 1_000_000_000, timezone.utc),
        )
        assert device.codigo_dispositivo == payload["device_code"]
        assert device.nombre == payload["device_code"]
        assert device.last_seen == datetime.fromtimestamp(
            message.raw.received_ns / 1_000_000_000, timezone.utc
        )
        with SessionLocal() as db:
            application = db.get(Aplicacion, application_id)
            assert application is not None
            assert application.last_seen == datetime.fromtimestamp(
                message.raw.received_ns / 1_000_000_000, timezone.utc
            )
    finally:
        with SessionLocal() as db:
            db.query(Dispositivo).filter(
                Dispositivo.id_aplicacion == application_id
            ).delete()
            db.query(Aplicacion).filter(
                Aplicacion.id_aplicacion == application_id
            ).delete()
            db.commit()


def test_desconexion_activa_estado_de_reconexion(tmp_path):
    service = pipeline(tmp_path)
    consumer = MqttConsumer(service)
    reason = SimpleNamespace(__str__=lambda self: "disconnect")
    consumer.on_disconnect(None, None, None, reason, None)
    assert service.metrics.connected is False
    assert service.metrics.reconnecting is True
    assert service.metrics.counters["retries"] == 1
    connected_reason = SimpleNamespace(is_failure=False)
    mqtt_client = SimpleNamespace(subscribe=lambda *args, **kwargs: None)
    consumer.on_connect(mqtt_client, None, None, connected_reason, None)
    assert service.metrics.connected is True
    assert service.metrics.reconnecting is False


def test_arranque_mqtt_usa_conexion_asincrona(tmp_path):
    service = pipeline(tmp_path)
    consumer = MqttConsumer(service)
    calls = []
    consumer.client.connect_async = lambda *args, **kwargs: calls.append("connect_async")
    consumer.client.loop_start = lambda: calls.append("loop_start")
    consumer.stop_event.set()
    consumer.run()
    service.stop()
    assert calls == ["connect_async", "loop_start"]
    assert consumer.client._reconnect_min_delay == 1
    assert consumer.client._reconnect_max_delay == 30
    consumer.on_connect_fail(None, None)
    assert service.metrics.reconnecting is True
    assert service.metrics.counters["retries"] == 1


def test_health_distingue_estados():
    now = time.time()
    base = {
        "heartbeat": now,
        "started_at": now,
        "connected": True,
        "queue_size": 0,
        "pending": 0,
        "unhealthy_after_seconds": 10,
    }
    assert evaluate(base, now)[0] == "healthy"
    assert evaluate({**base, "connected": False}, now)[0] == "degraded"
    assert evaluate({**base, "pending": 1}, now)[0] == "degraded"
    assert evaluate({**base, "heartbeat": now - 20}, now)[0] == "unhealthy"


def test_creacion_simultanea_del_mismo_dispositivo():
    application_code = f"concurrency-{uuid4()}"
    application_id = uuid4()
    with SessionLocal() as db:
        db.add(
            Aplicacion(
                id_aplicacion=application_id,
                codigo_aplicacion=application_code,
                nombre="Concurrency test",
                estado=True,
            )
        )
        db.commit()

    barrier = threading.Barrier(2)
    ids = []
    errors = []

    def create():
        try:
            barrier.wait(timeout=3)
            device = validar_o_crear_dispositivo(application_code, "same-device")
            ids.append(device.id_dispositivo)
        except Exception as error:
            errors.append(error)

    threads = [threading.Thread(target=create) for _ in range(2)]
    try:
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(timeout=5)
        assert errors == []
        assert len(ids) == 2
        assert len(set(ids)) == 1
    finally:
        with SessionLocal() as db:
            db.query(Dispositivo).filter(
                Dispositivo.id_aplicacion == application_id
            ).delete()
            db.query(Aplicacion).filter(
                Aplicacion.id_aplicacion == application_id
            ).delete()
            db.commit()
