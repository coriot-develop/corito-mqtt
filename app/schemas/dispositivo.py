from datetime import datetime
from uuid import UUID

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class DispositivoCreate(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    codigo_dispositivo: str = Field(
        alias="codigoDispositivo", min_length=1, max_length=100
    )
    nombre: str = Field(min_length=1, max_length=100)
    tipo_dispositivo: Literal["SENSOR", "ACTUADOR"] = Field(
        default="ACTUADOR", alias="tipoDispositivo"
    )
    estado: bool = True


class DispositivoUpdate(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    nombre: str | None = Field(default=None, min_length=1, max_length=100)
    tipo_dispositivo: Literal["SENSOR", "ACTUADOR"] | None = Field(
        default=None, alias="tipoDispositivo"
    )

    @model_validator(mode="after")
    def validar_cambios(self) -> "DispositivoUpdate":
        if not self.model_fields_set:
            raise ValueError("Debe enviar al menos un campo para actualizar")
        return self


class DispositivoResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id_dispositivo: UUID = Field(alias="idDispositivo")
    id_aplicacion: UUID = Field(alias="idAplicacion")
    codigo_dispositivo: str = Field(alias="codigoDispositivo")
    nombre: str
    tipo_dispositivo: Literal["SENSOR", "ACTUADOR"] = Field(
        alias="tipoDispositivo"
    )
    estado: bool
    fecha_registro: datetime = Field(alias="fechaRegistro")
    last_seen: datetime | None = None
    status: Literal["ONLINE", "OFFLINE"]
