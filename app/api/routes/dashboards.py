from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.crud import dashboard as crud
from app.db.session import get_db
from app.orm.dispositivo import Dispositivo
from app.orm.usuario import Usuario
from app.schemas.dashboard import (
    DashboardConfiguration,
    DashboardCreate,
    DashboardResponse,
    DashboardUpdate,
)
from app.services.access import (
    obtener_aplicacion_autorizada,
    obtener_dashboard_autorizado,
)
from app.services.auth import usuario_actual
from app.services.http_errors import manejar_error_integridad

router = APIRouter(prefix="/dashboards", tags=["dashboards"])
DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[Usuario, Depends(usuario_actual)]


def manejar_integridad_dashboard(
    db: Session, error: IntegrityError, accion: str
) -> None:
    manejar_error_integridad(
        db,
        error,
        recurso="el dashboard",
        accion=accion,
        mensajes_restriccion={
            "dashboard_id_aplicacion_fkey": (
                "La aplicación del dashboard ya no existe. Recargue sus aplicaciones."
            ),
            "dashboard_id_usuario_fkey": (
                "El usuario autenticado ya no existe. Inicie sesión nuevamente."
            ),
        },
    )


def validar_dispositivos_de_configuracion(
    db: Session,
    configuracion: DashboardConfiguration,
    id_aplicacion: UUID,
) -> None:
    ids = configuracion.ids_dispositivos()
    if not ids:
        return
    filas = db.execute(
        select(Dispositivo.id_dispositivo, Dispositivo.id_aplicacion).where(
            Dispositivo.id_dispositivo.in_(ids)
        )
    ).all()
    encontrados = {fila.id_dispositivo for fila in filas}
    if ids - encontrados:
        raise HTTPException(
            status_code=404,
            detail=(
                "configuracion referencia dispositivos inexistentes. "
                "Recargue los dispositivos y elimine esas referencias."
            ),
        )
    if any(fila.id_aplicacion != id_aplicacion for fila in filas):
        raise HTTPException(
            status_code=400,
            detail=(
                "configuracion contiene dispositivos que no pertenecen a la "
                "aplicación del dashboard."
            ),
        )


@router.post("", response_model=DashboardResponse, status_code=status.HTTP_201_CREATED)
def crear_dashboard(
    datos: DashboardCreate, db: DbSession, usuario: CurrentUser
) -> DashboardResponse:
    obtener_aplicacion_autorizada(db, usuario.id_usuario, datos.id_aplicacion)
    validar_dispositivos_de_configuracion(
        db, datos.configuracion, datos.id_aplicacion
    )
    try:
        return crud.crear_dashboard(db, usuario.id_usuario, datos)
    except IntegrityError as error:
        manejar_integridad_dashboard(db, error, "crear")


@router.get("", response_model=list[DashboardResponse])
def listar_dashboards(
    db: DbSession,
    usuario: CurrentUser,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 100,
) -> list[DashboardResponse]:
    return crud.listar_dashboards(db, usuario.id_usuario, offset, limit)


@router.get("/{id_dashboard}", response_model=DashboardResponse)
def obtener_dashboard(
    id_dashboard: UUID, db: DbSession, usuario: CurrentUser
) -> DashboardResponse:
    return obtener_dashboard_autorizado(db, usuario.id_usuario, id_dashboard)


@router.patch("/{id_dashboard}", response_model=DashboardResponse)
def editar_dashboard(
    id_dashboard: UUID,
    datos: DashboardUpdate,
    db: DbSession,
    usuario: CurrentUser,
) -> DashboardResponse:
    dashboard = obtener_dashboard_autorizado(
        db, usuario.id_usuario, id_dashboard
    )
    id_aplicacion = datos.id_aplicacion or dashboard.id_aplicacion
    if datos.id_aplicacion is not None:
        obtener_aplicacion_autorizada(db, usuario.id_usuario, id_aplicacion)
    configuracion = datos.configuracion or DashboardConfiguration.model_validate(
        dashboard.configuracion
    )
    validar_dispositivos_de_configuracion(db, configuracion, id_aplicacion)
    try:
        return crud.actualizar_dashboard(db, dashboard, datos)
    except IntegrityError as error:
        manejar_integridad_dashboard(db, error, "actualizar")


@router.delete("/{id_dashboard}", status_code=status.HTTP_204_NO_CONTENT)
def eliminar_dashboard(
    id_dashboard: UUID, db: DbSession, usuario: CurrentUser
) -> Response:
    dashboard = obtener_dashboard_autorizado(
        db, usuario.id_usuario, id_dashboard
    )
    try:
        crud.eliminar_dashboard(db, dashboard)
    except IntegrityError as error:
        manejar_integridad_dashboard(db, error, "eliminar")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
