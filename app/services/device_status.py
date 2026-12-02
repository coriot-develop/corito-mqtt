from datetime import datetime

from app.core.config import settings
from app.services.application_status import (
    ApplicationStatus,
    calcular_estado_actividad,
)


def calcular_estado_dispositivo(
    last_seen: datetime | None, *, now: datetime | None = None
) -> ApplicationStatus:
    return calcular_estado_actividad(
        last_seen,
        threshold_seconds=settings.device_online_threshold_seconds,
        now=now,
    )
