from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.orm.dashboard import Dashboard
from app.schemas.dashboard import DashboardCreate, DashboardUpdate


def crear_dashboard(
    db: Session, id_usuario: UUID, datos: DashboardCreate
) -> Dashboard:
    dashboard = Dashboard(
        id_usuario=id_usuario,
        **datos.model_dump(mode="json"),
    )
    db.add(dashboard)
    db.commit()
    db.refresh(dashboard)
    return dashboard


def listar_dashboards(
    db: Session, id_usuario: UUID, offset: int, limit: int
) -> list[Dashboard]:
    consulta = (
        select(Dashboard)
        .where(Dashboard.id_usuario == id_usuario)
        .order_by(Dashboard.fecha_actualizacion.desc())
        .offset(offset)
        .limit(limit)
    )
    return list(db.scalars(consulta).all())


def actualizar_dashboard(
    db: Session, dashboard: Dashboard, datos: DashboardUpdate
) -> Dashboard:
    cambios = datos.model_dump(exclude_unset=True, mode="json")
    for campo, valor in cambios.items():
        setattr(dashboard, campo, valor)
    dashboard.fecha_actualizacion = datetime.now(timezone.utc)
    db.commit()
    db.refresh(dashboard)
    return dashboard


def eliminar_dashboard(db: Session, dashboard: Dashboard) -> None:
    db.delete(dashboard)
    db.commit()
