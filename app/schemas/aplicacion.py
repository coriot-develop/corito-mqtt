from datetime import datetime
from typing import Literal
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, Field, field_validator


class AplicacionCreate(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    codigo_aplicacion: str | None = Field(
        default=None, alias="codigoAplicacion", min_length=1, max_length=50
    )
    nombre: str = Field(min_length=1, max_length=100)
    descripcion: str | None = Field(default=None, max_length=255)
    timezone: str = Field(default="America/Bogota", min_length=1, max_length=100)
    estado: bool = True

    @field_validator("codigo_aplicacion", "nombre")
    @classmethod
    def limpiar_texto(cls, value: str | None) -> str | None:
        return " ".join(value.split()) if value is not None else None

    @field_validator("timezone")
    @classmethod
    def validar_timezone(cls, value: str) -> str:
        value = value.strip()
        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError as error:
            raise ValueError("timezone debe ser un nombre IANA válido") from error
        return value


class AplicacionResponse(AplicacionCreate):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    codigo_aplicacion: str = Field(alias="codigoAplicacion")
    id_aplicacion: UUID = Field(alias="idAplicacion")
    fecha_creacion: datetime = Field(alias="fechaCreacion")
    last_seen: datetime | None = None
    status: Literal["ONLINE", "OFFLINE"]
