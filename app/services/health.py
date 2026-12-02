import json
import os
import socket
from concurrent.futures import ThreadPoolExecutor
from typing import TypedDict
from urllib.request import Request, urlopen

from sqlalchemy import text
from redis import Redis

from app.db.session import engine


class ServiceHealth(TypedDict):
    status: str
    detail: str


def _resultado_ok(detail: str) -> ServiceHealth:
    return {"status": "ok", "detail": detail}


def _resultado_error(error: Exception) -> ServiceHealth:
    return {"status": "error", "detail": str(error)}


def comprobar_postgresql() -> ServiceHealth:
    try:
        with engine.connect() as conexion:
            conexion.execute(text("SELECT 1"))
        return _resultado_ok("conexión disponible")
    except Exception as error:
        return _resultado_error(error)


def comprobar_influxdb() -> ServiceHealth:
    url = os.getenv("INFLUXDB_URL", "http://172.20.10.190:8086").rstrip("/")
    try:
        solicitud = Request(f"{url}/health", headers={"Accept": "application/json"})
        with urlopen(solicitud, timeout=2) as respuesta:
            contenido = json.loads(respuesta.read().decode("utf-8"))
        estado = contenido.get("status")
        if estado not in {"pass", "ok"}:
            raise RuntimeError(f"estado reportado: {estado or 'desconocido'}")
        return _resultado_ok("servicio disponible")
    except Exception as error:
        return _resultado_error(error)


def comprobar_mqtt() -> ServiceHealth:
    host = os.getenv("MQTT_HOST", "172.20.10.190")
    port = int(os.getenv("MQTT_PORT", "1883"))
    try:
        with socket.create_connection((host, port), timeout=2):
            pass
        return _resultado_ok("puerto MQTT disponible")
    except Exception as error:
        return _resultado_error(error)


def comprobar_redis() -> ServiceHealth:
    try:
        client = Redis(
            host=os.getenv("REDIS_HOST", "redis"),
            port=int(os.getenv("REDIS_PORT", "6379")),
            socket_connect_timeout=1,
            socket_timeout=1,
        )
        try:
            if not client.ping():
                raise RuntimeError("Redis no respondió PONG")
        finally:
            client.close()
        return _resultado_ok("servicio disponible")
    except Exception as error:
        return _resultado_error(error)


def comprobar_dependencias() -> dict[str, ServiceHealth]:
    comprobaciones = {
        "postgresql": comprobar_postgresql,
        "influxdb": comprobar_influxdb,
        "mqtt": comprobar_mqtt,
        "redis": comprobar_redis,
    }
    with ThreadPoolExecutor(max_workers=len(comprobaciones)) as executor:
        futuros = {
            nombre: executor.submit(comprobacion)
            for nombre, comprobacion in comprobaciones.items()
        }
        return {nombre: futuro.result() for nombre, futuro in futuros.items()}
