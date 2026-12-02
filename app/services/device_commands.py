import logging
import os
import queue
import threading
import time
from datetime import datetime, timezone
from typing import Any
from uuid import UUID, uuid4

import paho.mqtt.client as mqtt
from pydantic import ValidationError
from sqlalchemy import select

from app.db.session import SessionLocal
from app.orm.aplicacion import Aplicacion
from app.orm.comando_dispositivo import ComandoDispositivo
from app.orm.dispositivo import Dispositivo
from app.orm.temporizador_dispositivo import TemporizadorDispositivo
from app.schemas.comando_dispositivo import CommandResponsePayload

logger = logging.getLogger("mqtt-commands")

MQTT_HOST = os.getenv("MQTT_HOST", "172.20.10.190")
MQTT_PORT = int(os.getenv("MQTT_PORT", "1883"))
MQTT_USERNAME = os.getenv("MQTT_USERNAME")
MQTT_PASSWORD = os.getenv("MQTT_PASSWORD")
COMMAND_POLL_SECONDS = float(os.getenv("MQTT_COMMAND_POLL_SECONDS", "5"))
COMMAND_PUBLISH_TIMEOUT = float(os.getenv("MQTT_COMMAND_TIMEOUT_SECONDS", "5"))
COMMAND_RESPONSE_QUEUE_SIZE = int(os.getenv("MQTT_COMMAND_RESPONSE_QUEUE_SIZE", "200"))


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def crear_comando(
    db,
    temporizador: TemporizadorDispositivo,
    action: str,
) -> ComandoDispositivo:
    dispositivo = db.get(Dispositivo, temporizador.id_dispositivo)
    if dispositivo is None or dispositivo.tipo_dispositivo != "ACTUADOR":
        raise ValueError("El temporizador debe pertenecer a un ACTUADOR válido")
    aplicacion = db.get(Aplicacion, dispositivo.id_aplicacion)
    if aplicacion is None:
        raise ValueError("La aplicación del actuador no existe")

    command_id = uuid4()
    payload: dict[str, Any] = {
        "_codigo_aplicacion": aplicacion.codigo_aplicacion,
        "command_id": str(command_id),
        "action": action,
        "timer_id": str(temporizador.id_temporizador),
        "pump_code": dispositivo.codigo_dispositivo,
    }
    if action == "upsert":
        payload.update(
            {
                "enabled": temporizador.activo,
                "start_time": temporizador.hora_inicio.strftime("%H:%M"),
                "interval_seconds": temporizador.interval_seconds,
                "duration_seconds": temporizador.duracion_segundos,
                "days_of_week": temporizador.dias_semana,
            }
        )
    comando = ComandoDispositivo(
        command_id=command_id,
        id_temporizador=temporizador.id_temporizador,
        payload=payload,
        estado="PENDING",
    )
    temporizador.estado_sincronizacion = "PENDING"
    temporizador.fecha_sincronizacion = None
    db.add(comando)
    return comando


def reintentar_comando(db, temporizador: TemporizadorDispositivo) -> bool:
    comando = db.scalar(
        select(ComandoDispositivo)
        .where(
            ComandoDispositivo.id_temporizador == temporizador.id_temporizador,
            ComandoDispositivo.estado.in_(["ERROR", "REJECTED"]),
        )
        .order_by(ComandoDispositivo.fecha_creacion.desc())
        .limit(1)
    )
    if comando is None:
        return False
    comando.estado = "PENDING"
    comando.ultimo_error = None
    temporizador.estado_sincronizacion = "PENDING"
    temporizador.fecha_sincronizacion = None
    return True


def procesar_confirmacion(codigo_aplicacion: str, raw_payload: bytes) -> None:
    try:
        respuesta = CommandResponsePayload.model_validate_json(raw_payload)
    except ValidationError as error:
        logger.error("Confirmación MQTT inválida app=%s error=%s", codigo_aplicacion, error)
        return

    with SessionLocal() as db:
        comando = db.get(ComandoDispositivo, respuesta.command_id)
        if comando is None:
            logger.error(
                "Confirmación rechazada: command_id desconocido command_id=%s",
                respuesta.command_id,
            )
            return
        if comando.payload.get("_codigo_aplicacion") != codigo_aplicacion:
            logger.error(
                "Confirmación rechazada: aplicación no coincide command_id=%s",
                respuesta.command_id,
            )
            return
        if comando.payload.get("pump_code") != respuesta.pump_code:
            logger.error(
                "Confirmación rechazada: pump_code no coincide command_id=%s",
                respuesta.command_id,
            )
            return

        temporizador = (
            db.get(TemporizadorDispositivo, comando.id_temporizador)
            if comando.id_temporizador
            else None
        )
        now = utc_now()
        if respuesta.status == "received":
            comando.estado = "SENT"
        elif respuesta.status == "applied":
            comando.estado = "APPLIED"
            comando.fecha_confirmacion = now
            if temporizador is not None:
                enabled = comando.payload.get("enabled")
                if comando.payload.get("action") == "upsert" and isinstance(
                    enabled, bool
                ):
                    temporizador.activo = enabled
                temporizador.estado_sincronizacion = "SYNCED"
                temporizador.fecha_sincronizacion = now
        elif respuesta.status == "rejected":
            comando.estado = "REJECTED"
            comando.fecha_confirmacion = now
            comando.ultimo_error = "El microcontrolador rechazó el comando"
            if temporizador is not None:
                temporizador.estado_sincronizacion = "ERROR"
                temporizador.fecha_sincronizacion = now
        else:
            comando.estado = "ERROR"
            comando.fecha_confirmacion = now
            comando.ultimo_error = "El microcontrolador reportó un error"
            if temporizador is not None:
                temporizador.estado_sincronizacion = "ERROR"
                temporizador.fecha_sincronizacion = now
        db.commit()
        logger.info(
            "Confirmación aplicada command_id=%s status=%s",
            respuesta.command_id,
            respuesta.status,
        )


class CommandResponseWorker:
    def __init__(self, queue_size: int = COMMAND_RESPONSE_QUEUE_SIZE):
        self.queue: queue.Queue[tuple[str, bytes]] = queue.Queue(maxsize=queue_size)
        self.stop_event = threading.Event()
        self.thread = threading.Thread(
            target=self._run, name="command-response-worker", daemon=True
        )

    def start(self) -> None:
        self.thread.start()

    def enqueue(self, codigo_aplicacion: str, payload: bytes) -> bool:
        try:
            self.queue.put_nowait((codigo_aplicacion, payload))
            return True
        except queue.Full:
            logger.error("Cola de confirmaciones llena; respuesta rechazada")
            return False

    def _run(self) -> None:
        while not self.stop_event.is_set():
            try:
                codigo_aplicacion, payload = self.queue.get(timeout=0.5)
            except queue.Empty:
                continue
            try:
                procesar_confirmacion(codigo_aplicacion, payload)
            except Exception:
                logger.exception("Error procesando confirmación MQTT")
            finally:
                self.queue.task_done()

    def stop(self) -> None:
        self.stop_event.set()
        self.thread.join(timeout=5)


class CommandPublisher:
    def __init__(self):
        self.stop_event = threading.Event()
        self.connected = threading.Event()
        self.thread = threading.Thread(
            target=self._run, name="command-publisher", daemon=True
        )
        self.client = mqtt.Client(
            callback_api_version=mqtt.CallbackAPIVersion.VERSION2,
            client_id="coriot-command-publisher",
            protocol=mqtt.MQTTv311,
        )
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.client.reconnect_delay_set(min_delay=1, max_delay=30)
        if MQTT_USERNAME:
            self.client.username_pw_set(MQTT_USERNAME, MQTT_PASSWORD)

    def _on_connect(self, client, userdata, flags, reason_code, properties) -> None:
        if not reason_code.is_failure:
            self.connected.set()
            logger.info("Publicador de comandos conectado a MQTT")

    def _on_disconnect(self, client, userdata, flags, reason_code, properties) -> None:
        self.connected.clear()
        if not self.stop_event.is_set():
            logger.warning("Publicador de comandos desconectado reason=%s", reason_code)

    def start(self) -> None:
        self.client.connect_async(MQTT_HOST, MQTT_PORT, keepalive=60)
        self.client.loop_start()
        self.thread.start()

    def _run(self) -> None:
        while not self.stop_event.wait(COMMAND_POLL_SECONDS):
            if not self.connected.is_set():
                continue
            self.process_pending()

    def process_pending(self) -> None:
        with SessionLocal() as db:
            comandos = list(
                db.scalars(
                    select(ComandoDispositivo)
                    .where(ComandoDispositivo.estado.in_(["PENDING", "ERROR"]))
                    .order_by(ComandoDispositivo.fecha_creacion)
                    .limit(20)
                ).all()
            )
            for comando in comandos:
                comando.intentos += 1
                temporizador = (
                    db.get(TemporizadorDispositivo, comando.id_temporizador)
                    if comando.id_temporizador
                    else None
                )
                if temporizador is not None:
                    temporizador.estado_sincronizacion = "PENDING"
                    temporizador.fecha_sincronizacion = None
                codigo_aplicacion = self._codigo_aplicacion(db, comando)
                if codigo_aplicacion is None:
                    comando.estado = "ERROR"
                    comando.ultimo_error = "No se pudo resolver la aplicación del comando"
                    if temporizador is not None:
                        temporizador.estado_sincronizacion = "ERROR"
                        temporizador.fecha_sincronizacion = utc_now()
                    db.commit()
                    continue
                topic = f"coriot/{codigo_aplicacion}/commands"
                try:
                    info = self.client.publish(
                        topic,
                        payload=__import__("json").dumps(
                            {
                                key: value
                                for key, value in comando.payload.items()
                                if key != "_codigo_aplicacion"
                            }
                        ),
                        qos=1,
                        retain=False,
                    )
                    info.wait_for_publish(timeout=COMMAND_PUBLISH_TIMEOUT)
                    if not info.is_published():
                        raise TimeoutError("MQTT no confirmó la publicación")
                    comando.estado = "SENT"
                    comando.fecha_envio = utc_now()
                    comando.ultimo_error = None
                    db.commit()
                    logger.info(
                        "Comando publicado command_id=%s topic=%s",
                        comando.command_id,
                        topic,
                    )
                except Exception as error:
                    comando.estado = "ERROR"
                    comando.ultimo_error = str(error)[:1000]
                    if temporizador is not None:
                        temporizador.estado_sincronizacion = "ERROR"
                        temporizador.fecha_sincronizacion = utc_now()
                    db.commit()
                    logger.error(
                        "Fallo publicando comando command_id=%s error=%s",
                        comando.command_id,
                        error,
                    )

    @staticmethod
    def _codigo_aplicacion(db, comando: ComandoDispositivo) -> str | None:
        if codigo := comando.payload.get("_codigo_aplicacion"):
            return str(codigo)
        if comando.id_temporizador is not None:
            return db.scalar(
                select(Aplicacion.codigo_aplicacion)
                .join(Dispositivo, Dispositivo.id_aplicacion == Aplicacion.id_aplicacion)
                .join(
                    TemporizadorDispositivo,
                    TemporizadorDispositivo.id_dispositivo == Dispositivo.id_dispositivo,
                )
                .where(
                    TemporizadorDispositivo.id_temporizador
                    == comando.id_temporizador
                )
            )
        pump_code = comando.payload.get("pump_code")
        return db.scalar(
            select(Aplicacion.codigo_aplicacion)
            .join(Dispositivo, Dispositivo.id_aplicacion == Aplicacion.id_aplicacion)
            .where(Dispositivo.codigo_dispositivo == pump_code)
            .limit(1)
        )

    def stop(self) -> None:
        self.stop_event.set()
        self.thread.join(timeout=5)
        self.client.disconnect()
        self.client.loop_stop()
