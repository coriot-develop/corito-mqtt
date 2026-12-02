"""create configurable dashboard tables

Revision ID: 20260805_01
Revises: 20260801_01
Create Date: 2026-08-05
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20260805_01"
down_revision = "20260801_01"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "dashboard",
        sa.Column("idDashboard", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("idUsuario", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("idAplicacion", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("nombre", sa.String(100), nullable=False),
        sa.Column("descripcion", sa.String(255), nullable=True),
        sa.Column("activo", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "fechaCreacion",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["idUsuario"], ["usuarios.idUsuario"]),
        sa.ForeignKeyConstraint(["idAplicacion"], ["aplicaciones.idAplicacion"]),
        sa.PrimaryKeyConstraint("idDashboard"),
    )
    op.create_index("ix_dashboard_idUsuario", "dashboard", ["idUsuario"])
    op.create_index("ix_dashboard_idAplicacion", "dashboard", ["idAplicacion"])

    op.create_table(
        "dashboard_dispositivo",
        sa.Column(
            "idDashboardDispositivo", postgresql.UUID(as_uuid=True), nullable=False
        ),
        sa.Column("idDashboard", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("idDispositivo", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("orden", sa.SmallInteger(), nullable=True),
        sa.ForeignKeyConstraint(
            ["idDashboard"], ["dashboard.idDashboard"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["idDispositivo"], ["dispositivos.idDispositivo"]
        ),
        sa.PrimaryKeyConstraint("idDashboardDispositivo"),
        sa.UniqueConstraint(
            "idDashboard", "idDispositivo", name="uq_dashboard_dispositivo"
        ),
    )
    op.create_index(
        "ix_dashboard_dispositivo_idDashboard",
        "dashboard_dispositivo",
        ["idDashboard"],
    )
    op.create_index(
        "ix_dashboard_dispositivo_idDispositivo",
        "dashboard_dispositivo",
        ["idDispositivo"],
    )

    op.create_table(
        "dashboard_componente",
        sa.Column("idComponente", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("idDashboard", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("idDispositivo", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("tipo", sa.String(20), nullable=False),
        sa.Column("titulo", sa.String(100), nullable=False),
        sa.Column("variable", sa.String(100), nullable=True),
        sa.Column(
            "configuracion",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("posicionX", sa.SmallInteger(), nullable=True),
        sa.Column("posicionY", sa.SmallInteger(), nullable=True),
        sa.Column("ancho", sa.SmallInteger(), nullable=True),
        sa.Column("alto", sa.SmallInteger(), nullable=True),
        sa.Column("orden", sa.SmallInteger(), nullable=True),
        sa.CheckConstraint(
            "tipo IN ('CARD', 'CHART', 'MAP')",
            name="ck_dashboard_componente_tipo",
        ),
        sa.ForeignKeyConstraint(
            ["idDashboard"], ["dashboard.idDashboard"], ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["idDispositivo"], ["dispositivos.idDispositivo"]
        ),
        sa.PrimaryKeyConstraint("idComponente"),
    )
    op.create_index(
        "ix_dashboard_componente_idDashboard",
        "dashboard_componente",
        ["idDashboard"],
    )
    op.create_index(
        "ix_dashboard_componente_idDispositivo",
        "dashboard_componente",
        ["idDispositivo"],
    )


def downgrade() -> None:
    op.drop_table("dashboard_componente")
    op.drop_table("dashboard_dispositivo")
    op.drop_table("dashboard")
