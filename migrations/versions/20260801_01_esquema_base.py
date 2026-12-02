"""create the complete base schema

Revision ID: 20260801_01
Revises:
Create Date: 2026-08-01
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20260801_01"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "usuarios",
        sa.Column("idUsuario", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("nombre", sa.String(100), nullable=False),
        sa.Column("correo", sa.String(150), nullable=False),
        sa.Column("passwordHash", sa.String(255), nullable=False),
        sa.Column("estado", sa.Boolean(), nullable=False),
        sa.Column(
            "fechaCreacion",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("idUsuario"),
    )
    op.create_index("ix_usuarios_correo", "usuarios", ["correo"], unique=True)

    op.create_table(
        "aplicaciones",
        sa.Column("idAplicacion", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("codigoAplicacion", sa.String(50), nullable=False),
        sa.Column("nombre", sa.String(100), nullable=False),
        sa.Column("descripcion", sa.String(255), nullable=True),
        sa.Column("estado", sa.Boolean(), nullable=False),
        sa.Column(
            "fechaCreacion",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("idAplicacion"),
        sa.UniqueConstraint("codigoAplicacion"),
    )

    op.create_table(
        "dispositivos",
        sa.Column("idDispositivo", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("idAplicacion", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("codigoDispositivo", sa.String(100), nullable=False),
        sa.Column("nombre", sa.String(100), nullable=False),
        sa.Column("estado", sa.Boolean(), nullable=False),
        sa.Column(
            "fechaRegistro",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["idAplicacion"], ["aplicaciones.idAplicacion"]
        ),
        sa.PrimaryKeyConstraint("idDispositivo"),
        sa.UniqueConstraint(
            "idAplicacion",
            "codigoDispositivo",
            name="uq_dispositivo_aplicacion_codigo",
        ),
    )
    op.create_index(
        "ix_dispositivos_idAplicacion", "dispositivos", ["idAplicacion"]
    )

    op.create_table(
        "temporizador_dispositivo",
        sa.Column("idTemporizador", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("idDispositivo", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("nombre", sa.String(100), nullable=False),
        sa.Column("horaInicio", sa.Time(), nullable=False),
        sa.Column("duracionSegundos", sa.Integer(), nullable=False),
        sa.Column("diasSemana", postgresql.ARRAY(sa.SmallInteger()), nullable=False),
        sa.Column("activo", sa.Boolean(), nullable=False),
        sa.Column("estadoSincronizacion", sa.String(50), nullable=False),
        sa.Column("fechaSincronizacion", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            '"duracionSegundos" > 0',
            name="ck_temporizador_duracion_positiva",
        ),
        sa.CheckConstraint(
            'cardinality("diasSemana") > 0 AND '
            '"diasSemana" <@ ARRAY[1,2,3,4,5,6,7]::smallint[]',
            name="ck_temporizador_dias_semana",
        ),
        sa.ForeignKeyConstraint(
            ["idDispositivo"],
            ["dispositivos.idDispositivo"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("idTemporizador"),
    )
    op.create_index(
        "ix_temporizador_dispositivo_idDispositivo",
        "temporizador_dispositivo",
        ["idDispositivo"],
    )


def downgrade() -> None:
    op.drop_table("temporizador_dispositivo")
    op.drop_table("dispositivos")
    op.drop_table("aplicaciones")
    op.drop_table("usuarios")
