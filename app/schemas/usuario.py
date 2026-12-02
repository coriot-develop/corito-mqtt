from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class UsuarioBase(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    nombre: str = Field(min_length=2, max_length=100)
    correo: str = Field(alias="usuario", min_length=3, max_length=150)

    @field_validator("nombre")
    @classmethod
    def limpiar_nombre(cls, value: str) -> str:
        value = " ".join(value.split())
        if len(value) < 2:
            raise ValueError("El nombre debe tener al menos 2 caracteres")
        return value

    @field_validator("correo")
    @classmethod
    def normalizar_correo(cls, value: str) -> str:
        return value.strip().lower()


class UsuarioCreate(UsuarioBase):
    password: str = Field(min_length=8, max_length=128)
    estado: bool = True


class UsuarioUpdate(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    nombre: str = Field(default=None, min_length=2, max_length=100)
    correo: str = Field(
        default=None, alias="usuario", min_length=3, max_length=150
    )
    password: str = Field(default=None, min_length=8, max_length=128)
    estado: bool = Field(default=None)

    @field_validator("nombre")
    @classmethod
    def limpiar_nombre(cls, value: str | None) -> str | None:
        if value is None:
            return value
        value = " ".join(value.split())
        if len(value) < 2:
            raise ValueError("El nombre debe tener al menos 2 caracteres")
        return value

    @field_validator("correo")
    @classmethod
    def normalizar_correo(cls, value: str | None) -> str | None:
        return value.strip().lower() if value is not None else None

    @model_validator(mode="after")
    def validar_cambios(self) -> "UsuarioUpdate":
        if not self.model_fields_set:
            raise ValueError("Debe enviar al menos un campo para actualizar")
        return self


class UsuarioResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id_usuario: UUID = Field(alias="idUsuario")
    nombre: str
    correo: str = Field(alias="usuario")
    estado: bool
    fecha_creacion: datetime = Field(alias="fechaCreacion")
