from datetime import datetime, timezone
from typing import Literal

from app.core.config import settings

ApplicationStatus = Literal["ONLINE", "OFFLINE"]


def calcular_estado_actividad(
    last_seen: datetime | None,
    *,
    threshold_seconds: int,
    now: datetime | None = None,
) -> ApplicationStatus:
    if last_seen is None:
        return "OFFLINE"
    if last_seen.tzinfo is None:
        last_seen = last_seen.replace(tzinfo=timezone.utc)
    reference = now or datetime.now(timezone.utc)
    return (
        "ONLINE"
        if (reference - last_seen).total_seconds()
        <= threshold_seconds
        else "OFFLINE"
    )


def calcular_estado_aplicacion(
    last_seen: datetime | None, *, now: datetime | None = None
) -> ApplicationStatus:
    return calcular_estado_actividad(
        last_seen,
        threshold_seconds=settings.application_online_threshold_seconds,
        now=now,
    )
