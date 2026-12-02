"""Agrega clasificación sensor/actuador a dispositivos."""

from alembic import op
import sqlalchemy as sa

revision = "20260811_01"
down_revision = "20260806_01"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "dispositivos",
        sa.Column(
            "tipoDispositivo",
            sa.String(length=20),
            nullable=False,
            server_default="SENSOR",
        ),
    )
    op.create_check_constraint(
        "ck_dispositivo_tipo",
        "dispositivos",
        '"tipoDispositivo" IN (\'SENSOR\', \'ACTUADOR\')',
    )


def downgrade() -> None:
    op.drop_constraint("ck_dispositivo_tipo", "dispositivos", type_="check")
    op.drop_column("dispositivos", "tipoDispositivo")
