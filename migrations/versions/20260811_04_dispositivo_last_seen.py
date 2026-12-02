"""Agrega la última telemetría recibida por dispositivo."""

from alembic import op
import sqlalchemy as sa

revision = "20260811_04"
down_revision = "20260811_03"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "dispositivos",
        sa.Column("last_seen", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_dispositivos_last_seen", "dispositivos", ["last_seen"]
    )


def downgrade() -> None:
    op.drop_index("ix_dispositivos_last_seen", table_name="dispositivos")
    op.drop_column("dispositivos", "last_seen")
