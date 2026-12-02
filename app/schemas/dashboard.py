from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, JsonValue, field_validator, model_validator


class DashboardDeviceSelection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id_dispositivo: UUID
    orden: int | None = Field(default=None, ge=-32768, le=32767)


class DashboardElement(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id_componente: UUID | None = None
    id_dispositivo: UUID | None = None
    titulo: str = Field(min_length=1, max_length=100)
    variable: str | None = Field(default=None, max_length=100)
    configuracion: dict[str, JsonValue] = Field(default_factory=dict)
    posicion_x: int | None = Field(default=None, ge=-32768, le=32767)
    posicion_y: int | None = Field(default=None, ge=-32768, le=32767)
    ancho: int | None = Field(default=None, ge=1, le=32767)
    alto: int | None = Field(default=None, ge=1, le=32767)
    orden: int | None = Field(default=None, ge=-32768, le=32767)


class DashboardConfiguration(BaseModel):
    model_config = ConfigDict(extra="forbid")

    dispositivos: list[DashboardDeviceSelection] = Field(default_factory=list)
    cards: list[DashboardElement] = Field(default_factory=list)
    charts: list[DashboardElement] = Field(default_factory=list)
    map: list[DashboardElement] = Field(default_factory=list)
    visual: dict[str, JsonValue] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validar_dispositivos_unicos(self) -> "DashboardConfiguration":
        ids = [item.id_dispositivo for item in self.dispositivos]
        if len(ids) != len(set(ids)):
            raise ValueError("configuracion.dispositivos no puede repetir dispositivos")
        return self

    def ids_dispositivos(self) -> set[UUID]:
        ids = {item.id_dispositivo for item in self.dispositivos}
        for elemento in self.cards + self.charts + self.map:
            if elemento.id_dispositivo is not None:
                ids.add(elemento.id_dispositivo)
        return ids


class DashboardCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id_aplicacion: UUID
    nombre: str = Field(min_length=1, max_length=100)
    descripcion: str | None = Field(default=None, max_length=255)
    configuracion: DashboardConfiguration = Field(
        default_factory=DashboardConfiguration
    )

    @field_validator("nombre")
    @classmethod
    def limpiar_nombre(cls, value: str) -> str:
        return " ".join(value.split())


class DashboardUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    id_aplicacion: UUID | None = None
    nombre: str | None = Field(default=None, min_length=1, max_length=100)
    descripcion: str | None = Field(default=None, max_length=255)
    configuracion: DashboardConfiguration | None = None

    @field_validator("nombre")
    @classmethod
    def limpiar_nombre(cls, value: str | None) -> str | None:
        return " ".join(value.split()) if value is not None else None

    @model_validator(mode="after")
    def validar_cambios(self) -> "DashboardUpdate":
        if not self.model_fields_set:
            raise ValueError("Debe enviar al menos un campo para actualizar")
        return self


class DashboardResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_dashboard: UUID
    id_usuario: UUID
    id_aplicacion: UUID
    nombre: str
    descripcion: str | None
    configuracion: DashboardConfiguration
    fecha_creacion: datetime
    fecha_actualizacion: datetime
