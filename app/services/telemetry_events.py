import logging

from redis import Redis
from redis.exceptions import RedisError

from app.core.config import settings
from app.schemas.telemetry_event import TelemetryEvent

logger = logging.getLogger("telemetry-events")


class RedisTelemetryPublisher:
    def __init__(self, client: Redis | None = None) -> None:
        self.client = client or Redis(
            host=settings.redis_host,
            port=settings.redis_port,
            decode_responses=True,
            socket_connect_timeout=0.5,
            socket_timeout=0.5,
        )

    def publish(self, event: TelemetryEvent) -> bool:
        try:
            self.client.publish(settings.redis_channel, event.model_dump_json())
            return True
        except RedisError as error:
            logger.error(
                "No fue posible publicar telemetría en Redis app=%s device=%s error=%s",
                event.id_aplicacion,
                event.id_dispositivo,
                error,
            )
            return False

    def close(self) -> None:
        self.client.close()
