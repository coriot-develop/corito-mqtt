"""Agrega la última telemetría recibida por aplicación."""

from alembic import op
import sqlalchemy as sa

revision = "20260811_03"
down_revision = "20260811_02"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "aplicaciones",
        sa.Column("last_seen", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_aplicaciones_last_seen", "aplicaciones", ["last_seen"]
    )


def downgrade() -> None:
    op.drop_index("ix_aplicaciones_last_seen", table_name="aplicaciones")
    op.drop_column("aplicaciones", "last_seen")
