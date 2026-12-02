from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, JsonValue


class TelemetryEvent(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id_aplicacion: UUID
    id_dispositivo: UUID
    device_code: str
    tipo_datos: str
    timestamp: datetime
    measurements: dict[str, JsonValue]
