"""Consumidor MQTT resiliente con cola acotada, spool SQLite e idempotencia."""

from __future__ import annotations

import hashlib
import json
import logging
import os
import queue
import signal
import threading
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import paho.mqtt.client as mqtt
from influxdb_client import InfluxDBClient, Point
from influxdb_client.client.write_api import SYNCHRONOUS
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from app.db.session import SessionLocal
from app.orm.aplicacion import Aplicacion
from app.orm.dispositivo import Dispositivo
from app.services.telemetry_store import TelemetryStore
from app.services.device_commands import CommandPublisher, CommandResponseWorker
from app.schemas.telemetry_event import TelemetryEvent
from app.services.telemetry_events import RedisTelemetryPublisher

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("mqtt-influx")

MQTT_HOST = os.getenv("MQTT_HOST", "172.20.10.190")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_TOPIC = os.getenv("MQTT_TOPIC", "coriot/+/+")
MQTT_CLIENT_ID = os.getenv("MQTT_CLIENT_ID", "coriot-influx-writer")
MQTT_USERNAME = os.getenv("MQTT_USERNAME")
MQTT_PASSWORD = os.getenv("MQTT_PASSWORD")
MQTT_RECONNECT_MAX_SECONDS = int(os.getenv("MQTT_RECONNECT_MAX_SECONDS", "30"))

INFLUXDB_URL = os.getenv("INFLUXDB_URL", "http://172.20.10.190:8086")
INFLUXDB_TOKEN = os.environ["INFLUXDB_TOKEN"]
INFLUXDB_ORG = os.environ["INFLUXDB_ORG"]
INFLUXDB_BUCKET = os.environ["INFLUXDB_BUCKET"]
INFLUXDB_MEASUREMENT = os.getenv("INFLUXDB_MEASUREMENT", "coriot_uplink")
INFLUX_TIMEOUT_MS = int(os.getenv("INFLUX_TIMEOUT_MS", "3000"))
INFLUX_RETRIES = int(os.getenv("INFLUX_RETRIES", "3"))
INFLUX_RETRY_BASE_SECONDS = float(os.getenv("INFLUX_RETRY_BASE_SECONDS", "1"))
MQTT_MAX_FUTURE_SKEW_SECONDS = int(
    os.getenv("MQTT_MAX_FUTURE_SKEW_SECONDS", "300")
)

QUEUE_MAX_SIZE = int(os.getenv("MQTT_QUEUE_MAX_SIZE", "1000"))
MAX_PAYLOAD_BYTES = int(os.getenv("MQTT_MAX_PAYLOAD_BYTES", "1048576"))
SPOOL_PATH = os.getenv("MQTT_SPOOL_PATH", "/app/data/mqtt_pending.db")
REPLAY_INTERVAL_SECONDS = float(os.getenv("MQTT_REPLAY_INTERVAL_SECONDS", "5"))
HEALTH_PATH = os.getenv("MQTT_HEALTH_PATH", "/app/data/consumer_health.json")
HEALTH_UNHEALTHY_SECONDS = int(os.getenv("MQTT_HEALTH_UNHEALTHY_SECONDS", "120"))


class MensajeRechazado(ValueError):
    pass


@dataclass(frozen=True)
class RawMessage:
    topic: str
    payload: bytes
    received_ns: int
    spool_id: str | None = None


@dataclass(frozen=True)
class TelemetryMessage:
    raw: RawMessage
    message_id: str
    codigo_aplicacion: str
    tipo_datos: str
    device_code: str
    payload: dict[str, Any]
    timestamp_ns: int
    timestamp_source: str


class ConsumerMetrics:
    def __init__(self, health_path: str):
        self.health_path = Path(health_path)
        self.health_path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()
        self.started_at = time.time()
        self.connected = False
        self.reconnecting = True
        self.last_received: float | None = None
        self.last_processed: float | None = None
        self.last_error: str | None = None
        self.counters = {
            "received": 0, "queued": 0, "processed": 0, "rejected": 0,
            "duplicates": 0, "postgres_errors": 0, "influx_errors": 0,
            "redis_errors": 0,
            "retries": 0, "queue_full": 0,
        }

    def increment(self, name: str) -> None:
        with self.lock:
            self.counters[name] += 1
            if name == "received":
                self.last_received = time.time()
            elif name == "processed":
                self.last_processed = time.time()

    def connection(self, connected: bool, error: str | None = None) -> None:
        with self.lock:
            self.connected = connected
            self.reconnecting = not connected
            self.last_error = error

    def error(self, detail: str) -> None:
        with self.lock:
            self.last_error = detail[:1000]

    def snapshot(self, queue_size: int, pending: int) -> dict[str, Any]:
        with self.lock:
            return {
                "heartbeat": time.time(), "started_at": self.started_at,
                "connected": self.connected, "reconnecting": self.reconnecting,
                "queue_size": queue_size, "pending": pending,
                "last_received": self.last_received,
                "last_processed": self.last_processed,
                "last_error": self.last_error,
                "unhealthy_after_seconds": HEALTH_UNHEALTHY_SECONDS,
                **self.counters,
            }

    def write_health(self, queue_size: int, pending: int) -> None:
        snapshot = self.snapshot(queue_size, pending)
        temporary = self.health_path.with_suffix(".tmp")
        temporary.write_text(json.dumps(snapshot), encoding="utf-8")
        temporary.replace(self.health_path)


def extraer_ruta(topic: str) -> tuple[str, str]:
    partes = topic.split("/")
    if len(partes) != 3 or partes[0] != "coriot" or not partes[1] or not partes[2]:
        raise MensajeRechazado(
            "el tópico debe tener el formato coriot/{codigoAplicacion}/{tipoDatos}"
        )
    return partes[1], partes[2]


def extraer_device_code(payload: dict[str, Any]) -> str:
    device_code = payload.get("device_code")
    if not isinstance(device_code, str) or not device_code.strip():
        raise MensajeRechazado("el payload no contiene un device_code válido")
    device_code = device_code.strip()
    if len(device_code) > 100:
        raise MensajeRechazado("device_code supera los 100 caracteres")
    return device_code


def validar_payload_protocolo(payload: dict[str, Any]) -> None:
    campos_requeridos = {
        "protocol_version",
        "boot_id",
        "message_counter",
        "device_code",
        "timestamp",
        "measurements",
    }
    faltantes = sorted(campos_requeridos - payload.keys())
    if faltantes:
        raise MensajeRechazado(
            "faltan campos requeridos del protocolo: " + ", ".join(faltantes)
        )
    for campo in ("protocol_version", "boot_id", "message_counter", "timestamp"):
        valor = payload[campo]
        if isinstance(valor, bool) or not isinstance(valor, int) or valor < 0:
            raise MensajeRechazado(f"{campo} debe ser un entero no negativo")
    if payload["protocol_version"] < 1:
        raise MensajeRechazado("protocol_version debe ser mayor o igual a 1")
    if not isinstance(payload["measurements"], dict) or not payload["measurements"]:
        raise MensajeRechazado("measurements debe ser un objeto no vacío")


def identidad_mensaje(
    codigo_aplicacion: str, device_code: str, payload: dict[str, Any]
) -> str:
    boot_id = payload.get("boot_id")
    counter = payload.get("message_counter")
    if boot_id is not None and counter is not None:
        identity = [codigo_aplicacion, device_code, str(boot_id), str(counter)]
    else:
        # Fallback: retransmisiones con el mismo JSON producen la misma identidad.
        identity = [
            codigo_aplicacion,
            device_code,
            json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")),
        ]
    return hashlib.sha256("\x1f".join(identity).encode()).hexdigest()


def normalizar_timestamp_ns(
    timestamp_dispositivo: int,
    received_ns: int,
    max_future_skew_seconds: int = MQTT_MAX_FUTURE_SKEW_SECONDS,
) -> tuple[int, str]:
    timestamp_ns = timestamp_dispositivo * 1_000_000_000
    max_future_ns = max_future_skew_seconds * 1_000_000_000
    if timestamp_ns > received_ns + max_future_ns:
        return received_ns, "received_at"
    return timestamp_ns, "device"


def preparar_mensaje(raw: RawMessage) -> TelemetryMessage:
    codigo_aplicacion, tipo_datos = extraer_ruta(raw.topic)
    try:
        payload = json.loads(raw.payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise MensajeRechazado(f"payload JSON inválido: {error}") from error
    if not isinstance(payload, dict):
        raise MensajeRechazado("el mensaje JSON debe ser un objeto")
    validar_payload_protocolo(payload)
    device_code = extraer_device_code(payload)
    timestamp_ns, timestamp_source = normalizar_timestamp_ns(
        payload["timestamp"], raw.received_ns
    )
    if timestamp_source == "received_at":
        logger.warning(
            "Timestamp futuro normalizado topic=%s device_code=%s "
            "device_timestamp=%s received_timestamp=%s max_skew_seconds=%s",
            raw.topic,
            device_code,
            payload["timestamp"],
            raw.received_ns // 1_000_000_000,
            MQTT_MAX_FUTURE_SKEW_SECONDS,
        )
    return TelemetryMessage(
        raw=raw,
        message_id=identidad_mensaje(codigo_aplicacion, device_code, payload),
        codigo_aplicacion=codigo_aplicacion,
        tipo_datos=tipo_datos,
        device_code=device_code,
        payload=payload,
        timestamp_ns=timestamp_ns,
        timestamp_source=timestamp_source,
    )


def validar_o_crear_dispositivo(
    codigo_aplicacion: str,
    device_code: str,
    received_at: datetime | None = None,
) -> Dispositivo:
    received_at = received_at or datetime.now(timezone.utc)
    with SessionLocal() as db:
        aplicacion = db.scalar(
            select(Aplicacion).where(
                Aplicacion.codigo_aplicacion == codigo_aplicacion
            )
        )
        if aplicacion is None:
            raise MensajeRechazado(
                f"la aplicación '{codigo_aplicacion}' no existe en PostgreSQL"
            )
        aplicacion.last_seen = received_at
        consulta = select(Dispositivo).where(
            Dispositivo.id_aplicacion == aplicacion.id_aplicacion,
            Dispositivo.codigo_dispositivo == device_code,
        )
        dispositivo = db.scalar(consulta)
        if dispositivo is not None:
            dispositivo.last_seen = received_at
            db.flush()
            db.expunge(dispositivo)
            db.commit()
            return dispositivo
        dispositivo = Dispositivo(
            id_aplicacion=aplicacion.id_aplicacion,
            codigo_dispositivo=device_code,
            nombre=device_code,
            estado=True,
            last_seen=received_at,
        )
        db.add(dispositivo)
        try:
            db.commit()
            db.refresh(dispositivo)
            db.expunge(dispositivo)
            logger.info(
                "Dispositivo registrado app=%s device_code=%s",
                codigo_aplicacion,
                device_code,
            )
            return dispositivo
        except IntegrityError:
            db.rollback()
            aplicacion = db.scalar(
                select(Aplicacion).where(
                    Aplicacion.codigo_aplicacion == codigo_aplicacion
                )
            )
            if aplicacion is not None:
                aplicacion.last_seen = received_at
            dispositivo = db.scalar(consulta)
            if dispositivo is None:
                raise
            dispositivo.last_seen = received_at
            db.commit()
            db.refresh(dispositivo)
            db.expunge(dispositivo)
            logger.info(
                "Registro simultáneo resuelto app=%s device_code=%s",
                codigo_aplicacion,
                device_code,
            )
            return dispositivo


def normalizar_campos(payload: dict[str, Any]) -> tuple[dict[str, Any], dict[str, str]]:
    fields: dict[str, Any] = {}
    types: dict[str, str] = {}
    measurements = payload.get("measurements")
    if not isinstance(measurements, dict) or not measurements:
        raise MensajeRechazado("measurements debe ser un objeto no vacío")
    for name, value in measurements.items():
        field = str(name)
        if value is None:
            continue
        if isinstance(value, bool):
            fields[field], types[field] = value, "boolean"
        elif isinstance(value, (int, float)):
            fields[field], types[field] = float(value), "float"
        elif isinstance(value, str):
            fields[field], types[field] = value, "string"
        elif isinstance(value, (dict, list)):
            fields[field] = json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
            types[field] = "string"
        else:
            raise MensajeRechazado(f"la variable '{field}' tiene un tipo no soportado")
    if not fields:
        raise MensajeRechazado("el mensaje no contiene campos almacenables")
    return fields, types


class InfluxWriter:
    def __init__(self):
        self.client = InfluxDBClient(
            url=INFLUXDB_URL, token=INFLUXDB_TOKEN, org=INFLUXDB_ORG,
            timeout=INFLUX_TIMEOUT_MS,
        )
        self.write_api = self.client.write_api(write_options=SYNCHRONOUS)

    def write(
        self, message: TelemetryMessage, dispositivo: Dispositivo, fields: dict[str, Any]
    ) -> None:
        point = (
            Point(INFLUXDB_MEASUREMENT)
            .tag("codigo_aplicacion", message.codigo_aplicacion)
            .tag("tipo_datos", message.tipo_datos)
            .tag("device_code", message.device_code)
            .tag("id_dispositivo", str(dispositivo.id_dispositivo))
            .tag("message_id", message.message_id)
            .tag("mqtt_topic", message.raw.topic)
            .tag("protocol_version", str(message.payload["protocol_version"]))
            .tag("timestamp_source", message.timestamp_source)
            .time(message.timestamp_ns)
        )
        if message.payload.get("boot_id") is not None:
            point.tag("boot_id", str(message.payload["boot_id"]))
        if message.payload.get("message_counter") is not None:
            point.tag("message_counter", str(message.payload["message_counter"]))
        for name, value in fields.items():
            point.field(name, value)
        self.write_api.write(bucket=INFLUXDB_BUCKET, org=INFLUXDB_ORG, record=point)

    def close(self) -> None:
        self.write_api.close()
        self.client.close()


class TelemetryPipeline:
    def __init__(
        self,
        *,
        store: TelemetryStore | None = None,
        writer: Any | None = None,
        event_publisher: Any | None = None,
        device_resolver: Callable[[str, str, datetime], Dispositivo] = validar_o_crear_dispositivo,
        queue_size: int = QUEUE_MAX_SIZE,
        retries: int = INFLUX_RETRIES,
        retry_base: float = INFLUX_RETRY_BASE_SECONDS,
    ):
        self.store = store or TelemetryStore(SPOOL_PATH)
        self.writer = writer or InfluxWriter()
        self.event_publisher = event_publisher or RedisTelemetryPublisher()
        self.device_resolver = device_resolver
        self.queue: queue.Queue[RawMessage] = queue.Queue(maxsize=queue_size)
        self.metrics = ConsumerMetrics(HEALTH_PATH)
        self.retries = retries
        self.retry_base = retry_base
        self.stop_event = threading.Event()
        self.worker = threading.Thread(target=self._worker_loop, name="telemetry-worker", daemon=True)
        self.replayer = threading.Thread(target=self._replay_loop, name="telemetry-replay", daemon=True)

    @staticmethod
    def raw_spool_id(raw: RawMessage) -> str:
        return hashlib.sha256(raw.topic.encode() + b"\0" + raw.payload).hexdigest()

    def enqueue(self, raw: RawMessage) -> bool:
        self.metrics.increment("received")
        try:
            self.queue.put_nowait(raw)
            self.metrics.increment("queued")
            logger.info("Mensaje MQTT en cola topic=%s queue_size=%s", raw.topic, self.queue.qsize())
            return True
        except queue.Full:
            self.metrics.increment("queue_full")
            spool_id = self.raw_spool_id(raw)
            try:
                self.store.save_pending(
                    spool_id, raw.topic, raw.payload, raw.received_ns, "cola interna llena"
                )
                logger.warning("Cola llena; mensaje persistido spool_id=%s", spool_id)
            except Exception as error:
                self.metrics.increment("rejected")
                self.metrics.error(str(error))
                logger.exception("Cola llena y fallo al persistir el mensaje")
            return False

    def start(self) -> None:
        self.worker.start()
        self.replayer.start()

    def stop(self) -> None:
        self.stop_event.set()
        self.worker.join(timeout=5)
        self.replayer.join(timeout=5)
        self.writer.close()
        self.event_publisher.close()

    def process(self, raw: RawMessage) -> None:
        message: TelemetryMessage | None = None
        try:
            message = preparar_mensaje(raw)
            fields, field_types = normalizar_campos(message.payload)
            incompatible = self.store.validate_field_types(
                INFLUXDB_MEASUREMENT, field_types
            )
            if incompatible:
                raise MensajeRechazado(
                    "tipos incompatibles: " + "; ".join(incompatible)
                )
            dispositivo = self.device_resolver(
                message.codigo_aplicacion,
                message.device_code,
                datetime.fromtimestamp(raw.received_ns / 1_000_000_000, timezone.utc),
            )
            if self.store.is_processed(message.message_id):
                self.metrics.increment("duplicates")
                self.store.delete_pending(raw.spool_id, message.message_id)
                logger.info("Mensaje duplicado omitido message_id=%s", message.message_id)
                return
            last_error: Exception | None = None
            for attempt in range(1, self.retries + 1):
                try:
                    self.writer.write(message, dispositivo, fields)
                    self.store.mark_processed(message.message_id)
                    self.store.delete_pending(raw.spool_id, message.message_id)
                    self.metrics.increment("processed")
                    event = TelemetryEvent(
                        id_aplicacion=dispositivo.id_aplicacion,
                        id_dispositivo=dispositivo.id_dispositivo,
                        device_code=message.device_code,
                        tipo_datos=message.tipo_datos,
                        timestamp=datetime.fromtimestamp(
                            message.timestamp_ns / 1_000_000_000,
                            timezone.utc,
                        ),
                        measurements=fields,
                    )
                    if not self.event_publisher.publish(event):
                        self.metrics.increment("redis_errors")
                    logger.info(
                        "Mensaje procesado message_id=%s app=%s device_code=%s queue_size=%s",
                        message.message_id, message.codigo_aplicacion,
                        message.device_code, self.queue.qsize(),
                    )
                    return
                except Exception as error:
                    last_error = error
                    self.metrics.increment("influx_errors")
                    if attempt < self.retries:
                        delay = min(self.retry_base * (2 ** (attempt - 1)), 10)
                        self.metrics.increment("retries")
                        logger.warning(
                            "Reintento InfluxDB attempt=%s/%s delay=%ss error=%s",
                            attempt, self.retries, delay, error,
                        )
                        self.stop_event.wait(delay)
            assert last_error is not None
            self.store.save_pending(
                message.message_id, raw.topic, raw.payload, raw.received_ns,
                f"InfluxDB: {last_error}", REPLAY_INTERVAL_SECONDS,
            )
            self.metrics.error(str(last_error))
            logger.error("InfluxDB agotó reintentos; mensaje persistido message_id=%s", message.message_id)
        except MensajeRechazado as error:
            self.metrics.increment("rejected")
            self.store.delete_pending(raw.spool_id)
            logger.error("Mensaje rechazado topic=%s error=%s", raw.topic, error)
        except SQLAlchemyError as error:
            self.metrics.increment("postgres_errors")
            spool_id = message.message_id if message else self.raw_spool_id(raw)
            self.store.save_pending(
                spool_id, raw.topic, raw.payload, raw.received_ns,
                f"PostgreSQL: {error}", REPLAY_INTERVAL_SECONDS,
            )
            self.metrics.error(str(error))
            logger.exception("Error PostgreSQL; mensaje persistido spool_id=%s", spool_id)
        except Exception as error:
            spool_id = message.message_id if message else self.raw_spool_id(raw)
            self.store.save_pending(
                spool_id, raw.topic, raw.payload, raw.received_ns,
                f"interno: {error}", REPLAY_INTERVAL_SECONDS,
            )
            self.metrics.error(str(error))
            logger.exception("Error inesperado; mensaje persistido spool_id=%s", spool_id)

    def _worker_loop(self) -> None:
        while not self.stop_event.is_set():
            try:
                raw = self.queue.get(timeout=0.5)
            except queue.Empty:
                continue
            try:
                self.process(raw)
            finally:
                self.queue.task_done()

    def _replay_loop(self) -> None:
        while not self.stop_event.wait(REPLAY_INTERVAL_SECONDS):
            for pending in self.store.claim_pending(20, REPLAY_INTERVAL_SECONDS * 2):
                raw = RawMessage(
                    pending.topic, pending.payload, pending.received_ns, pending.spool_id
                )
                try:
                    self.queue.put_nowait(raw)
                    self.metrics.increment("queued")
                    logger.info("Mensaje pendiente reencolado spool_id=%s", pending.spool_id)
                except queue.Full:
                    self.store.release_pending(pending.spool_id, REPLAY_INTERVAL_SECONDS)
                    break


class MqttConsumer:
    def __init__(
        self,
        pipeline: TelemetryPipeline,
        response_worker: CommandResponseWorker | None = None,
        command_publisher: CommandPublisher | None = None,
    ):
        self.pipeline = pipeline
        self.response_worker = response_worker or CommandResponseWorker()
        self.command_publisher = command_publisher or CommandPublisher()
        self.stop_event = threading.Event()
        self.client = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id=MQTT_CLIENT_ID,
            protocol=mqtt.MQTTv311,
        )
        self.client.on_connect = self.on_connect
        self.client.on_connect_fail = self.on_connect_fail
        self.client.on_disconnect = self.on_disconnect
        self.client.on_message = self.on_message
        self.client.reconnect_delay_set(min_delay=1, max_delay=MQTT_RECONNECT_MAX_SECONDS)
        if MQTT_USERNAME:
            self.client.username_pw_set(MQTT_USERNAME, MQTT_PASSWORD)

    def on_connect(self, client, userdata, flags, reason_code, properties) -> None:
        if reason_code.is_failure:
            self.pipeline.metrics.connection(False, str(reason_code))
            logger.error("Conexión MQTT rechazada reason=%s", reason_code)
            return
        client.subscribe(MQTT_TOPIC, qos=1)
        self.pipeline.metrics.connection(True)
        logger.info("MQTT conectado y suscrito topic=%s host=%s:%s", MQTT_TOPIC, MQTT_HOST, MQTT_PORT)

    def on_connect_fail(self, client, userdata) -> None:
        self.pipeline.metrics.connection(False, "falló la conexión TCP con MQTT")
        self.pipeline.metrics.increment("retries")
        logger.warning(
            "No fue posible conectar con MQTT; nuevo intento con espera progresiva hasta %ss",
            MQTT_RECONNECT_MAX_SECONDS,
        )

    def on_disconnect(self, client, userdata, disconnect_flags, reason_code, properties) -> None:
        self.pipeline.metrics.connection(False, str(reason_code))
        if not self.stop_event.is_set():
            self.pipeline.metrics.increment("retries")
            logger.warning(
                "MQTT desconectado reason=%s; Paho reintentará con espera progresiva hasta %ss",
                reason_code, MQTT_RECONNECT_MAX_SECONDS,
            )
        else:
            logger.info("MQTT desconectado durante apagado")

    def on_message(self, client, userdata, message: mqtt.MQTTMessage) -> None:
        payload = bytes(message.payload)
        if len(payload) > MAX_PAYLOAD_BYTES:
            self.pipeline.metrics.increment("received")
            self.pipeline.metrics.increment("rejected")
            logger.error("Mensaje rechazado: payload excede %s bytes topic=%s", MAX_PAYLOAD_BYTES, message.topic)
            return
        try:
            codigo_aplicacion, tipo_datos = extraer_ruta(message.topic)
        except MensajeRechazado as error:
            self.pipeline.metrics.increment("received")
            self.pipeline.metrics.increment("rejected")
            logger.error("Mensaje rechazado topic=%s error=%s", message.topic, error)
            return
        if tipo_datos == "commands":
            logger.debug("Comando saliente ignorado por telemetría topic=%s", message.topic)
            return
        if tipo_datos == "command-response":
            self.response_worker.enqueue(codigo_aplicacion, payload)
            return
        self.pipeline.enqueue(RawMessage(message.topic, payload, time.time_ns()))

    def run(self) -> None:
        self.pipeline.start()
        self.response_worker.start()
        self.command_publisher.start()
        logger.info("Iniciando conexión MQTT asíncrona host=%s:%s", MQTT_HOST, MQTT_PORT)
        self.client.connect_async(MQTT_HOST, MQTT_PORT, keepalive=60)
        self.client.loop_start()
        while not self.stop_event.wait(2):
            try:
                self.pipeline.metrics.write_health(
                    self.pipeline.queue.qsize(), self.pipeline.store.pending_count()
                )
            except Exception:
                logger.exception("No fue posible actualizar el estado del consumidor")

    def stop(self) -> None:
        self.stop_event.set()
        self.client.disconnect()
        self.client.loop_stop()
        self.command_publisher.stop()
        self.response_worker.stop()
        self.pipeline.stop()


def main() -> None:
    pipeline = TelemetryPipeline()
    consumer = MqttConsumer(pipeline)
    signal.signal(signal.SIGTERM, lambda *_: consumer.stop())
    signal.signal(signal.SIGINT, lambda *_: consumer.stop())
    consumer.run()


if __name__ == "__main__":
    main()
