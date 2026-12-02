from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import Boolean, DateTime, String, func
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Aplicacion(Base):
    __tablename__ = "aplicaciones"

    id_aplicacion: Mapped[UUID] = mapped_column(
        "idAplicacion", PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )
    codigo_aplicacion: Mapped[str] = mapped_column(
        "codigoAplicacion", String(50), unique=True, nullable=False
    )
    nombre: Mapped[str] = mapped_column(String(100), nullable=False)
    descripcion: Mapped[str | None] = mapped_column(String(255), nullable=True)
    timezone: Mapped[str] = mapped_column(
        String(100), nullable=False, default="America/Bogota",
        server_default="America/Bogota"
    )
    estado: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    fecha_creacion: Mapped[datetime] = mapped_column(
        "fechaCreacion", DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    last_seen: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )

    @property
    def status(self) -> str:
        from app.services.application_status import calcular_estado_aplicacion

        return calcular_estado_aplicacion(self.last_seen)

    dispositivos: Mapped[list["Dispositivo"]] = relationship(
        back_populates="aplicacion"
    )


from app.orm.dispositivo import Dispositivo  # noqa: E402
