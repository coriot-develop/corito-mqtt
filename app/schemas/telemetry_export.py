from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class TelemetryExportCreate(BaseModel):
    id_dispositivos: list[UUID] = Field(default_factory=list, max_length=500)
    sensores: list[str] = Field(default_factory=list, max_length=200)
    desde: datetime | None = None
    hasta: datetime | None = None

    @field_validator("sensores")
    @classmethod
    def validar_sensores(cls, values: list[str]) -> list[str]:
        normalized: list[str] = []
        for value in values:
            value = value.strip()
            if not value or len(value) > 100:
                raise ValueError("Cada sensor debe tener entre 1 y 100 caracteres")
            if value not in normalized:
                normalized.append(value)
        return normalized

    @field_validator("id_dispositivos")
    @classmethod
    def eliminar_ids_duplicados(cls, values: list[UUID]) -> list[UUID]:
        return list(dict.fromkeys(values))

    @field_validator("desde", "hasta")
    @classmethod
    def fechas_con_zona_horaria(cls, value: datetime | None) -> datetime | None:
        if value is not None and value.tzinfo is None:
            raise ValueError("Las fechas deben incluir zona horaria, por ejemplo Z")
        return value

    @model_validator(mode="after")
    def rango_valido(self) -> "TelemetryExportCreate":
        if self.desde is not None and self.hasta is not None and self.desde >= self.hasta:
            raise ValueError("desde debe ser anterior a hasta")
        return self


class TelemetryExportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id_exportacion: UUID
    id_aplicacion: UUID
    id_usuario: UUID
    device_ids: list[str]
    sensors: list[str]
    start_at: datetime | None
    end_at: datetime | None
    status: str
    row_count: int | None
    error: str | None
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    download_url: str | None = None
