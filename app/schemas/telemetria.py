from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, JsonValue


class VariableTelemetriaResponse(BaseModel):
    id_dispositivo: UUID
    codigo_dispositivo: str
    nombre_dispositivo: str
    variable: str
    valor: JsonValue
    fecha_medicion: datetime
    tipo_datos: str


class PuntoHistoricoResponse(BaseModel):
    timestamp: datetime
    value: float


class HistoricoTelemetriaResponse(BaseModel):
    variable: str
    unit: str | None = None
    range: str
    points: list[PuntoHistoricoResponse]
