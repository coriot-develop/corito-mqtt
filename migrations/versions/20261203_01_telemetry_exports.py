"""Persist asynchronous telemetry export jobs."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20261203_01"
down_revision = "20260812_01"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "telemetry_export",
        sa.Column(
            "id_exportacion",
            postgresql.UUID(as_uuid=True),
            nullable=False,
        ),
        sa.Column("id_aplicacion", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("id_usuario", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("device_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("device_codes", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("sensors", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("start_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("end_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "status",
            sa.String(length=20),
            server_default="PENDING",
            nullable=False,
        ),
        sa.Column("row_count", sa.Integer(), nullable=True),
        sa.Column("error", sa.String(length=1000), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            "status IN ('PENDING', 'PROCESSING', 'COMPLETED', 'FAILED', 'EXPIRED')",
            name="ck_telemetry_export_status",
        ),
        sa.ForeignKeyConstraint(
            ["id_aplicacion"],
            ["aplicaciones.idAplicacion"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["id_usuario"], ["usuarios.idUsuario"], ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id_exportacion"),
    )
    op.create_index(
        "ix_telemetry_export_id_aplicacion",
        "telemetry_export",
        ["id_aplicacion"],
    )
    op.create_index(
        "ix_telemetry_export_id_usuario",
        "telemetry_export",
        ["id_usuario"],
    )
    op.create_index("ix_telemetry_export_status", "telemetry_export", ["status"])


def downgrade() -> None:
    op.drop_index("ix_telemetry_export_status", table_name="telemetry_export")
    op.drop_index("ix_telemetry_export_id_usuario", table_name="telemetry_export")
    op.drop_index("ix_telemetry_export_id_aplicacion", table_name="telemetry_export")
    op.drop_table("telemetry_export")
