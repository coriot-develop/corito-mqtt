from datetime import datetime, time
from uuid import UUID, uuid4

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Integer, SmallInteger, String, Time
from sqlalchemy.dialects.postgresql import ARRAY, UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class TemporizadorDispositivo(Base):
    __tablename__ = "temporizador_dispositivo"
    __table_args__ = (
        CheckConstraint(
            '"duracionSegundos" > 0',
            name="ck_temporizador_duracion_positiva",
        ),
        CheckConstraint(
            '"estadoSincronizacion" IN (\'PENDING\', \'SYNCED\', \'ERROR\')',
            name="ck_temporizador_estado_sincronizacion",
        ),
        CheckConstraint(
            'cardinality("diasSemana") > 0 AND '
            '"diasSemana" <@ ARRAY[1,2,3,4,5,6,7]::smallint[]',
            name="ck_temporizador_dias_semana",
        ),
        CheckConstraint(
            "interval_seconds IS NULL OR interval_seconds > 0",
            name="ck_temporizador_intervalo_positivo",
        ),
    )

    id_temporizador: Mapped[UUID] = mapped_column(
        "idTemporizador", PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )
    id_dispositivo: Mapped[UUID] = mapped_column(
        "idDispositivo",
        PG_UUID(as_uuid=True),
        ForeignKey("dispositivos.idDispositivo", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    nombre: Mapped[str] = mapped_column(String(100), nullable=False)
    hora_inicio: Mapped[time] = mapped_column("horaInicio", Time, nullable=False)
    duracion_segundos: Mapped[int] = mapped_column(
        "duracionSegundos", Integer, nullable=False
    )
    interval_seconds: Mapped[int | None] = mapped_column(Integer, nullable=True)
    dias_semana: Mapped[list[int]] = mapped_column(
        "diasSemana", ARRAY(SmallInteger), nullable=False
    )
    activo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    estado_sincronizacion: Mapped[str] = mapped_column(
        "estadoSincronizacion", String(50), nullable=False, default="PENDING"
    )
    fecha_sincronizacion: Mapped[datetime | None] = mapped_column(
        "fechaSincronizacion", DateTime(timezone=True), nullable=True
    )

    dispositivo: Mapped["Dispositivo"] = relationship(back_populates="temporizadores")
    comandos: Mapped[list["ComandoDispositivo"]] = relationship(
        back_populates="temporizador", passive_deletes=True
    )


from app.orm.dispositivo import Dispositivo  # noqa: E402
from app.orm.comando_dispositivo import ComandoDispositivo  # noqa: E402
