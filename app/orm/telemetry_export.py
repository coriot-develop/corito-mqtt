from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.dialects.postgresql import JSONB, UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class TelemetryExport(Base):
    __tablename__ = "telemetry_export"
    __table_args__ = (
        CheckConstraint(
            "status IN ('PENDING', 'PROCESSING', 'COMPLETED', 'FAILED', 'EXPIRED')",
            name="ck_telemetry_export_status",
        ),
    )

    id_exportacion: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )
    id_aplicacion: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("aplicaciones.idAplicacion", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    id_usuario: Mapped[UUID] = mapped_column(
        PG_UUID(as_uuid=True),
        ForeignKey("usuarios.idUsuario", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    device_ids: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    device_codes: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    sensors: Mapped[list[str]] = mapped_column(JSONB, nullable=False, default=list)
    start_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    end_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="PENDING", server_default="PENDING", index=True
    )
    row_count: Mapped[int | None] = mapped_column(Integer)
    error: Mapped[str | None] = mapped_column(String(1000))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
