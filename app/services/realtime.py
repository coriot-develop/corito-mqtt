from __future__ import annotations

import asyncio
import json
import logging
from contextlib import suppress
from uuid import UUID

from fastapi import WebSocket
from redis.asyncio import Redis
from redis.exceptions import RedisError
from sqlalchemy import select

from app.core.config import settings
from app.db.session import SessionLocal
from app.orm.usuario import UsuarioAplicacion
from app.schemas.telemetry_event import TelemetryEvent

logger = logging.getLogger("telemetry-realtime")


def usuarios_con_acceso(id_aplicacion: UUID, usuarios: set[UUID]) -> set[UUID]:
    if not usuarios:
        return set()
    with SessionLocal() as db:
        return set(
            db.scalars(
                select(UsuarioAplicacion.id_usuario).where(
                    UsuarioAplicacion.id_aplicacion == id_aplicacion,
                    UsuarioAplicacion.id_usuario.in_(usuarios),
                )
            ).all()
        )


class TelemetryHub:
    def __init__(self) -> None:
        self._connections: dict[WebSocket, UUID] = {}
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket, id_usuario: UUID) -> None:
        await websocket.accept()
        async with self._lock:
            self._connections[websocket] = id_usuario

    async def disconnect(self, websocket: WebSocket) -> None:
        async with self._lock:
            self._connections.pop(websocket, None)

    async def broadcast(self, event: TelemetryEvent) -> int:
        async with self._lock:
            connections = list(self._connections.items())
        authorized = await asyncio.to_thread(
            usuarios_con_acceso,
            event.id_aplicacion,
            {id_usuario for _, id_usuario in connections},
        )
        payload = json.loads(event.model_dump_json())
        delivered = 0
        disconnected: list[WebSocket] = []
        for websocket, id_usuario in connections:
            if id_usuario not in authorized:
                continue
            try:
                await websocket.send_json(payload)
                delivered += 1
            except Exception:
                disconnected.append(websocket)
        if disconnected:
            async with self._lock:
                for websocket in disconnected:
                    self._connections.pop(websocket, None)
        return delivered


telemetry_hub = TelemetryHub()


class RedisTelemetryListener:
    async def run(self) -> None:
        delay = 1
        while True:
            client: Redis | None = None
            pubsub = None
            try:
                client = Redis(
                    host=settings.redis_host,
                    port=settings.redis_port,
                    decode_responses=True,
                    socket_connect_timeout=2,
                )
                pubsub = client.pubsub()
                await pubsub.subscribe(settings.redis_channel)
                logger.info(
                    "Listener Redis suscrito channel=%s",
                    settings.redis_channel,
                )
                delay = 1
                async for message in pubsub.listen():
                    if message.get("type") != "message":
                        continue
                    try:
                        event = TelemetryEvent.model_validate_json(message["data"])
                    except Exception as error:
                        logger.error("Evento Redis inválido error=%s", error)
                        continue
                    delivered = await telemetry_hub.broadcast(event)
                    logger.debug(
                        "Evento WebSocket distribuido app=%s clientes=%s",
                        event.id_aplicacion,
                        delivered,
                    )
            except asyncio.CancelledError:
                raise
            except RedisError as error:
                logger.warning(
                    "Listener Redis desconectado; reintento en %ss error=%s",
                    delay,
                    error,
                )
                await asyncio.sleep(delay)
                delay = min(delay * 2, 30)
            finally:
                if pubsub is not None:
                    with suppress(Exception):
                        await pubsub.aclose()
                if client is not None:
                    with suppress(Exception):
                        await client.aclose()


redis_telemetry_listener = RedisTelemetryListener()
