from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class ComandoDispositivo(Base):
    __tablename__ = "comando_dispositivo"
    __table_args__ = (
        CheckConstraint(
            "estado IN ('PENDING', 'SENT', 'APPLIED', 'REJECTED', 'ERROR')",
            name="ck_comando_estado",
        ),
    )

    command_id: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )
    id_temporizador: Mapped[UUID | None] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey(
            "temporizador_dispositivo.idTemporizador", ondelete="SET NULL"
        ),
        nullable=True,
        index=True,
    )
    payload: Mapped[dict] = mapped_column(JSONB, nullable=False)
    estado: Mapped[str] = mapped_column(String(20), nullable=False, default="PENDING", index=True)
    intentos: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    ultimo_error: Mapped[str | None] = mapped_column(String(1000), nullable=True)
    fecha_creacion: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    fecha_envio: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    fecha_confirmacion: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    temporizador: Mapped["TemporizadorDispositivo | None"] = relationship(
        back_populates="comandos"
    )


from app.orm.temporizador_dispositivo import TemporizadorDispositivo  # noqa: E402
