from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.orm.aplicacion import Aplicacion
from app.orm.dashboard import Dashboard
from app.orm.dispositivo import Dispositivo
from app.orm.usuario import UsuarioAplicacion


def tiene_acceso_aplicacion(
    db: Session, id_usuario: UUID, id_aplicacion: UUID
) -> bool:
    return db.scalar(
        select(UsuarioAplicacion.id_usuario).where(
            UsuarioAplicacion.id_usuario == id_usuario,
            UsuarioAplicacion.id_aplicacion == id_aplicacion,
        )
    ) is not None


def obtener_aplicacion_autorizada(
    db: Session, id_usuario: UUID, id_aplicacion: UUID
) -> Aplicacion:
    aplicacion = db.get(Aplicacion, id_aplicacion)
    if aplicacion is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Aplicación no encontrada")
    if not tiene_acceso_aplicacion(db, id_usuario, id_aplicacion):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Sin acceso a la aplicación")
    return aplicacion


def obtener_dispositivo_autorizado(
    db: Session, id_usuario: UUID, id_dispositivo: UUID
) -> Dispositivo:
    dispositivo = db.get(Dispositivo, id_dispositivo)
    if dispositivo is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispositivo no encontrado")
    obtener_aplicacion_autorizada(db, id_usuario, dispositivo.id_aplicacion)
    return dispositivo


def obtener_dashboard_autorizado(
    db: Session, id_usuario: UUID, id_dashboard: UUID
) -> Dashboard:
    dashboard = db.get(Dashboard, id_dashboard)
    if dashboard is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dashboard no encontrado")
    if dashboard.id_usuario != id_usuario:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Sin acceso al dashboard")
    obtener_aplicacion_autorizada(db, id_usuario, dashboard.id_aplicacion)
    return dashboard
