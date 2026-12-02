"""associate users and applications

Revision ID: 20260806_01
Revises: 20260805_01
Create Date: 2026-08-06
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20260806_01"
down_revision = "20260805_01"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table("usuario_aplicacion"):
        op.create_table(
            "usuario_aplicacion",
            sa.Column("idUsuario", postgresql.UUID(as_uuid=True), nullable=False),
            sa.Column("idAplicacion", postgresql.UUID(as_uuid=True), nullable=False),
            sa.ForeignKeyConstraint(
                ["idUsuario"], ["usuarios.idUsuario"], ondelete="CASCADE"
            ),
            sa.ForeignKeyConstraint(
                ["idAplicacion"], ["aplicaciones.idAplicacion"], ondelete="CASCADE"
            ),
            sa.PrimaryKeyConstraint("idUsuario", "idAplicacion"),
        )
        op.create_index(
            "ix_usuario_aplicacion_idAplicacion",
            "usuario_aplicacion",
            ["idAplicacion"],
        )

    # Conserva el acceso de propietarios de dashboards existentes.
    op.execute(
        sa.text(
            'INSERT INTO usuario_aplicacion ("idUsuario", "idAplicacion") '
            'SELECT DISTINCT "idUsuario", "idAplicacion" FROM dashboard '
            'ON CONFLICT DO NOTHING'
        )
    )
    # Las aplicaciones antiguas sin dashboard se asignan al usuario más antiguo.
    op.execute(
        sa.text(
            'INSERT INTO usuario_aplicacion ("idUsuario", "idAplicacion") '
            'SELECT (SELECT "idUsuario" FROM usuarios ORDER BY "fechaCreacion" LIMIT 1), '
            'a."idAplicacion" FROM aplicaciones a '
            'WHERE NOT EXISTS (SELECT 1 FROM usuario_aplicacion ua '
            'WHERE ua."idAplicacion" = a."idAplicacion") '
            'AND EXISTS (SELECT 1 FROM usuarios)'
        )
    )


def downgrade() -> None:
    op.drop_table("usuario_aplicacion")
