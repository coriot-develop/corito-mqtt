from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import Boolean, DateTime, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Usuario(Base):
    __tablename__ = "usuarios"

    id_usuario: Mapped[UUID] = mapped_column(
        "idUsuario", PG_UUID(as_uuid=True), primary_key=True, default=uuid4
    )
    nombre: Mapped[str] = mapped_column(String(100), nullable=False)
    correo: Mapped[str] = mapped_column(String(150), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column("passwordHash", String(255), nullable=False)
    estado: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    fecha_creacion: Mapped[datetime] = mapped_column(
        "fechaCreacion", DateTime(timezone=True), nullable=False, server_default=func.now()
    )

    aplicaciones: Mapped[list["UsuarioAplicacion"]] = relationship(
        back_populates="usuario", cascade="all, delete-orphan"
    )


class UsuarioAplicacion(Base):
    __tablename__ = "usuario_aplicacion"

    id_usuario: Mapped[UUID] = mapped_column(
        "idUsuario",
        PG_UUID(as_uuid=True),
        ForeignKey("usuarios.idUsuario", ondelete="CASCADE"),
        primary_key=True,
    )
    id_aplicacion: Mapped[UUID] = mapped_column(
        "idAplicacion",
        PG_UUID(as_uuid=True),
        ForeignKey("aplicaciones.idAplicacion", ondelete="CASCADE"),
        primary_key=True,
        index=True,
    )

    usuario: Mapped[Usuario] = relationship(back_populates="aplicaciones")
