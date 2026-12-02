"""Agrega timezone de aplicación y persistencia de comandos MQTT."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20260811_02"
down_revision = "20260811_01"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "aplicaciones",
        sa.Column(
            "timezone",
            sa.String(length=100),
            nullable=False,
            server_default="America/Bogota",
        ),
    )
    op.execute(
        'UPDATE temporizador_dispositivo SET "estadoSincronizacion" = '
        "CASE UPPER(\"estadoSincronizacion\") "
        "WHEN 'SYNCED' THEN 'SYNCED' WHEN 'ERROR' THEN 'ERROR' ELSE 'PENDING' END"
    )
    op.create_check_constraint(
        "ck_temporizador_estado_sincronizacion",
        "temporizador_dispositivo",
        '"estadoSincronizacion" IN (\'PENDING\', \'SYNCED\', \'ERROR\')',
    )
    op.create_table(
        "comando_dispositivo",
        sa.Column("command_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("id_temporizador", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("payload", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("estado", sa.String(length=20), nullable=False),
        sa.Column("intentos", sa.Integer(), server_default="0", nullable=False),
        sa.Column("ultimo_error", sa.String(length=1000), nullable=True),
        sa.Column(
            "fecha_creacion",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("fecha_envio", sa.DateTime(timezone=True), nullable=True),
        sa.Column("fecha_confirmacion", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "estado IN ('PENDING', 'SENT', 'APPLIED', 'REJECTED', 'ERROR')",
            name="ck_comando_estado",
        ),
        sa.ForeignKeyConstraint(
            ["id_temporizador"],
            ["temporizador_dispositivo.idTemporizador"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("command_id"),
    )
    op.create_index(
        "ix_comando_dispositivo_estado", "comando_dispositivo", ["estado"]
    )
    op.create_index(
        "ix_comando_dispositivo_id_temporizador",
        "comando_dispositivo",
        ["id_temporizador"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_comando_dispositivo_id_temporizador",
        table_name="comando_dispositivo",
    )
    op.drop_index("ix_comando_dispositivo_estado", table_name="comando_dispositivo")
    op.drop_table("comando_dispositivo")
    op.drop_constraint(
        "ck_temporizador_estado_sincronizacion",
        "temporizador_dispositivo",
        type_="check",
    )
    op.drop_column("aplicaciones", "timezone")
