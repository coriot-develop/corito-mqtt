from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Dispositivo(Base):
    __tablename__ = "dispositivos"
    __table_args__ = (
        UniqueConstraint(
            "idAplicacion",
            "codigoDispositivo",
            name="uq_dispositivo_aplicacion_codigo",
        ),
        CheckConstraint(
            '"tipoDispositivo" IN (\'SENSOR\', \'ACTUADOR\')',
            name="ck_dispositivo_tipo",
        ),
    )

    id_dispositivo: Mapped[UUID] = mapped_column(
        "idDispositivo", PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )
    id_aplicacion: Mapped[UUID] = mapped_column(
        "idAplicacion",
        PG_UUID(as_uuid=True),
        ForeignKey("aplicaciones.idAplicacion"),
        nullable=False,
        index=True,
    )
    codigo_dispositivo: Mapped[str] = mapped_column(
        "codigoDispositivo", String(100), nullable=False
    )
    nombre: Mapped[str] = mapped_column(String(100), nullable=False)
    tipo_dispositivo: Mapped[str] = mapped_column(
        "tipoDispositivo", String(20), nullable=False, default="SENSOR",
        server_default="SENSOR"
    )
    estado: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    fecha_registro: Mapped[datetime] = mapped_column(
        "fechaRegistro", DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    last_seen: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )

    @property
    def status(self) -> str:
        from app.services.device_status import calcular_estado_dispositivo

        return calcular_estado_dispositivo(self.last_seen)

    aplicacion: Mapped["Aplicacion"] = relationship(back_populates="dispositivos")
    temporizadores: Mapped[list["TemporizadorDispositivo"]] = relationship(
        back_populates="dispositivo",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


from app.orm.aplicacion import Aplicacion  # noqa: E402
from app.orm.temporizador_dispositivo import TemporizadorDispositivo  # noqa: E402
