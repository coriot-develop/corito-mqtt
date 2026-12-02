from datetime import datetime, time
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class TemporizadorBase(BaseModel):
    nombre: str = Field(min_length=1, max_length=100)
    hora_inicio: time = Field(alias="horaInicio")
    duracion_segundos: int = Field(alias="duracionSegundos", gt=0)
    interval_seconds: int | None = Field(
        default=None, alias="intervalSeconds", ge=0
    )
    dias_semana: list[int] = Field(alias="diasSemana", min_length=1, max_length=7)
    activo: bool = True

    @field_validator("nombre")
    @classmethod
    def limpiar_nombre(cls, value: str) -> str:
        return " ".join(value.split())

    @field_validator("dias_semana")
    @classmethod
    def validar_dias(cls, value: list[int]) -> list[int]:
        if any(day < 1 or day > 7 for day in value):
            raise ValueError("Los días deben estar entre 1 y 7")
        if len(set(value)) != len(value):
            raise ValueError("Los días de la semana no pueden repetirse")
        return sorted(value)

    @field_validator("interval_seconds")
    @classmethod
    def normalizar_intervalo(cls, value: int | None) -> int | None:
        return None if value == 0 else value


class TemporizadorCreate(TemporizadorBase):
    model_config = ConfigDict(populate_by_name=True, extra="forbid")


class TemporizadorUpdate(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    nombre: str = Field(default=None, min_length=1, max_length=100)
    hora_inicio: time = Field(default=None, alias="horaInicio")
    duracion_segundos: int = Field(
        default=None, alias="duracionSegundos", gt=0
    )
    interval_seconds: int | None = Field(
        default=None, alias="intervalSeconds", ge=0
    )
    dias_semana: list[int] = Field(
        default=None, alias="diasSemana", min_length=1, max_length=7
    )
    activo: bool = Field(default=None)

    @field_validator("nombre")
    @classmethod
    def limpiar_nombre(cls, value: str | None) -> str | None:
        return " ".join(value.split()) if value is not None else None

    @field_validator("dias_semana")
    @classmethod
    def validar_dias(cls, value: list[int] | None) -> list[int] | None:
        if value is None:
            return value
        if any(day < 1 or day > 7 for day in value):
            raise ValueError("Los días deben estar entre 1 y 7")
        if len(set(value)) != len(value):
            raise ValueError("Los días de la semana no pueden repetirse")
        return sorted(value)

    @field_validator("interval_seconds")
    @classmethod
    def normalizar_intervalo(cls, value: int | None) -> int | None:
        return None if value == 0 else value

    @model_validator(mode="after")
    def validar_cambios(self) -> "TemporizadorUpdate":
        if not self.model_fields_set:
            raise ValueError("Debe enviar al menos un campo para actualizar")
        return self


class TemporizadorResponse(TemporizadorBase):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id_temporizador: UUID = Field(alias="idTemporizador")
    id_dispositivo: UUID = Field(alias="idDispositivo")
    estado_sincronizacion: Literal["PENDING", "SYNCED", "ERROR"] = Field(
        alias="estadoSincronizacion"
    )
    fecha_sincronizacion: datetime | None = Field(
        default=None, alias="fechaSincronizacion"
    )
