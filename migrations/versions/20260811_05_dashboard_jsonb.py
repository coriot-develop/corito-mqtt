"""Consolida dashboards en una sola tabla con configuración JSONB."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20260811_05"
down_revision = "20260811_04"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "dashboard",
        sa.Column(
            "configuracion",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
    )
    op.add_column(
        "dashboard",
        sa.Column(
            "fecha_actualizacion",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.execute(
        """
        UPDATE dashboard AS d
        SET configuracion = jsonb_build_object(
            'dispositivos', COALESCE((
                SELECT jsonb_agg(
                    jsonb_build_object(
                        'id_dispositivo', dd."idDispositivo",
                        'orden', dd.orden
                    ) ORDER BY dd.orden NULLS LAST, dd."idDashboardDispositivo"
                )
                FROM dashboard_dispositivo AS dd
                WHERE dd."idDashboard" = d."idDashboard"
            ), '[]'::jsonb),
            'cards', COALESCE((
                SELECT jsonb_agg(
                    jsonb_build_object(
                        'id_componente', dc."idComponente",
                        'id_dispositivo', dc."idDispositivo",
                        'titulo', dc.titulo,
                        'variable', dc.variable,
                        'configuracion', dc.configuracion,
                        'posicion_x', dc."posicionX",
                        'posicion_y', dc."posicionY",
                        'ancho', dc.ancho,
                        'alto', dc.alto,
                        'orden', dc.orden
                    ) ORDER BY dc.orden NULLS LAST, dc."idComponente"
                )
                FROM dashboard_componente AS dc
                WHERE dc."idDashboard" = d."idDashboard" AND dc.tipo = 'CARD'
            ), '[]'::jsonb),
            'charts', COALESCE((
                SELECT jsonb_agg(
                    jsonb_build_object(
                        'id_componente', dc."idComponente",
                        'id_dispositivo', dc."idDispositivo",
                        'titulo', dc.titulo,
                        'variable', dc.variable,
                        'configuracion', dc.configuracion,
                        'posicion_x', dc."posicionX",
                        'posicion_y', dc."posicionY",
                        'ancho', dc.ancho,
                        'alto', dc.alto,
                        'orden', dc.orden
                    ) ORDER BY dc.orden NULLS LAST, dc."idComponente"
                )
                FROM dashboard_componente AS dc
                WHERE dc."idDashboard" = d."idDashboard" AND dc.tipo = 'CHART'
            ), '[]'::jsonb),
            'map', COALESCE((
                SELECT jsonb_agg(
                    jsonb_build_object(
                        'id_componente', dc."idComponente",
                        'id_dispositivo', dc."idDispositivo",
                        'titulo', dc.titulo,
                        'variable', dc.variable,
                        'configuracion', dc.configuracion,
                        'posicion_x', dc."posicionX",
                        'posicion_y', dc."posicionY",
                        'ancho', dc.ancho,
                        'alto', dc.alto,
                        'orden', dc.orden
                    ) ORDER BY dc.orden NULLS LAST, dc."idComponente"
                )
                FROM dashboard_componente AS dc
                WHERE dc."idDashboard" = d."idDashboard" AND dc.tipo = 'MAP'
            ), '[]'::jsonb),
            'visual', '{}'::jsonb
        ),
        fecha_actualizacion = d."fechaCreacion"
        """
    )

    op.drop_table("dashboard_componente")
    op.drop_table("dashboard_dispositivo")
    op.drop_index("ix_dashboard_idAplicacion", table_name="dashboard")
    op.drop_index("ix_dashboard_idUsuario", table_name="dashboard")
    op.drop_column("dashboard", "activo")
    op.alter_column("dashboard", "idDashboard", new_column_name="id_dashboard")
    op.alter_column("dashboard", "idUsuario", new_column_name="id_usuario")
    op.alter_column("dashboard", "idAplicacion", new_column_name="id_aplicacion")
    op.alter_column("dashboard", "fechaCreacion", new_column_name="fecha_creacion")
    op.execute(
        'ALTER TABLE dashboard RENAME CONSTRAINT "dashboard_idUsuario_fkey" '
        "TO dashboard_id_usuario_fkey"
    )
    op.execute(
        'ALTER TABLE dashboard RENAME CONSTRAINT "dashboard_idAplicacion_fkey" '
        "TO dashboard_id_aplicacion_fkey"
    )
    op.create_index("ix_dashboard_id_usuario", "dashboard", ["id_usuario"])
    op.create_index("ix_dashboard_id_aplicacion", "dashboard", ["id_aplicacion"])


def downgrade() -> None:
    op.drop_index("ix_dashboard_id_aplicacion", table_name="dashboard")
    op.drop_index("ix_dashboard_id_usuario", table_name="dashboard")
    op.execute(
        "ALTER TABLE dashboard RENAME CONSTRAINT dashboard_id_usuario_fkey "
        'TO "dashboard_idUsuario_fkey"'
    )
    op.execute(
        "ALTER TABLE dashboard RENAME CONSTRAINT dashboard_id_aplicacion_fkey "
        'TO "dashboard_idAplicacion_fkey"'
    )
    op.alter_column("dashboard", "fecha_creacion", new_column_name="fechaCreacion")
    op.alter_column("dashboard", "id_aplicacion", new_column_name="idAplicacion")
    op.alter_column("dashboard", "id_usuario", new_column_name="idUsuario")
    op.alter_column("dashboard", "id_dashboard", new_column_name="idDashboard")
    op.add_column(
        "dashboard",
        sa.Column("activo", sa.Boolean(), server_default=sa.text("true"), nullable=False),
    )
    op.create_index("ix_dashboard_idUsuario", "dashboard", ["idUsuario"])
    op.create_index("ix_dashboard_idAplicacion", "dashboard", ["idAplicacion"])

    op.create_table(
        "dashboard_dispositivo",
        sa.Column("idDashboardDispositivo", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("idDashboard", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("idDispositivo", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("orden", sa.SmallInteger(), nullable=True),
        sa.ForeignKeyConstraint(["idDashboard"], ["dashboard.idDashboard"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["idDispositivo"], ["dispositivos.idDispositivo"]),
        sa.UniqueConstraint("idDashboard", "idDispositivo", name="uq_dashboard_dispositivo"),
    )
    op.create_table(
        "dashboard_componente",
        sa.Column("idComponente", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("idDashboard", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("idDispositivo", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("tipo", sa.String(20), nullable=False),
        sa.Column("titulo", sa.String(100), nullable=False),
        sa.Column("variable", sa.String(100), nullable=True),
        sa.Column("configuracion", postgresql.JSONB(), server_default=sa.text("'{}'::jsonb"), nullable=False),
        sa.Column("posicionX", sa.SmallInteger(), nullable=True),
        sa.Column("posicionY", sa.SmallInteger(), nullable=True),
        sa.Column("ancho", sa.SmallInteger(), nullable=True),
        sa.Column("alto", sa.SmallInteger(), nullable=True),
        sa.Column("orden", sa.SmallInteger(), nullable=True),
        sa.CheckConstraint("tipo IN ('CARD', 'CHART', 'MAP')", name="ck_dashboard_componente_tipo"),
        sa.ForeignKeyConstraint(["idDashboard"], ["dashboard.idDashboard"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["idDispositivo"], ["dispositivos.idDispositivo"]),
    )
    op.execute(
        """
        INSERT INTO dashboard_dispositivo
            ("idDashboardDispositivo", "idDashboard", "idDispositivo", orden)
        SELECT gen_random_uuid(), d."idDashboard",
               (item->>'id_dispositivo')::uuid,
               (item->>'orden')::smallint
        FROM dashboard d,
             jsonb_array_elements(d.configuracion->'dispositivos') AS item;

        INSERT INTO dashboard_componente
            ("idComponente", "idDashboard", "idDispositivo", tipo, titulo,
             variable, configuracion, "posicionX", "posicionY", ancho, alto, orden)
        SELECT COALESCE((item->>'id_componente')::uuid, gen_random_uuid()),
               d."idDashboard", (item->>'id_dispositivo')::uuid, bucket.tipo,
               item->>'titulo', item->>'variable',
               COALESCE(item->'configuracion', '{}'::jsonb),
               (item->>'posicion_x')::smallint, (item->>'posicion_y')::smallint,
               (item->>'ancho')::smallint, (item->>'alto')::smallint,
               (item->>'orden')::smallint
        FROM dashboard d
        CROSS JOIN LATERAL (
            VALUES ('CARD', d.configuracion->'cards'),
                   ('CHART', d.configuracion->'charts'),
                   ('MAP', d.configuracion->'map')
        ) AS bucket(tipo, elementos)
        CROSS JOIN LATERAL jsonb_array_elements(bucket.elementos) AS item;
        """
    )
    op.drop_column("dashboard", "fecha_actualizacion")
    op.drop_column("dashboard", "configuracion")
