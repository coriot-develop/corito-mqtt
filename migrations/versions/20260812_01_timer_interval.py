"""Agrega repetición periódica opcional a temporizadores."""

from alembic import op
import sqlalchemy as sa

revision = "20260812_01"
down_revision = "20260811_05"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "temporizador_dispositivo",
        sa.Column("interval_seconds", sa.Integer(), nullable=True),
    )
    op.create_check_constraint(
        "ck_temporizador_intervalo_positivo",
        "temporizador_dispositivo",
        "interval_seconds IS NULL OR interval_seconds > 0",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_temporizador_intervalo_positivo",
        "temporizador_dispositivo",
        type_="check",
    )
    op.drop_column("temporizador_dispositivo", "interval_seconds")
