from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.crud import usuario as crud
from app.db.session import get_db
from app.orm.dashboard import Dashboard
from app.orm.usuario import Usuario, UsuarioAplicacion
from app.schemas.usuario import UsuarioCreate, UsuarioResponse, UsuarioUpdate
from app.services.auth import usuario_actual
from app.services.http_errors import manejar_error_integridad

router = APIRouter(
    prefix="/usuarios",
    tags=["usuarios"],
    dependencies=[Depends(usuario_actual)],
)
DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[Usuario, Depends(usuario_actual)]


def manejar_integridad_usuario(db: Session, error: IntegrityError, accion: str) -> None:
    manejar_error_integridad(
        db,
        error,
        recurso="el usuario",
        accion=accion,
        mensajes_restriccion={
            "ix_usuarios_correo": (
                "El nombre de usuario ya está registrado. Use un nombre de usuario diferente."
            ),
            "dashboard_idUsuario_fkey": (
                "No se puede eliminar el usuario mientras tenga dashboards. Elimine sus dashboards primero."
            ),
        },
    )


@router.post(
    "",
    response_model=UsuarioResponse,
    status_code=status.HTTP_201_CREATED,
)
def crear_usuario(datos: UsuarioCreate, db: DbSession) -> UsuarioResponse:
    try:
        return crud.crear_usuario(db, datos)
    except IntegrityError as error:
        manejar_integridad_usuario(db, error, "crear")


@router.get("", response_model=list[UsuarioResponse])
def listar_usuarios(
    db: DbSession,
    usuario_actual: CurrentUser,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 100,
) -> list[UsuarioResponse]:
    return [usuario_actual] if offset == 0 else []


def obtener_usuario_propio(
    id_usuario: UUID, db: Session, usuario_actual: Usuario
) -> Usuario:
    usuario = crud.obtener_usuario(db, id_usuario)
    if usuario is None:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    if usuario.id_usuario != usuario_actual.id_usuario:
        raise HTTPException(status_code=403, detail="Solo puede acceder a su propio usuario")
    return usuario


@router.get(
    "/{id_usuario}",
    response_model=UsuarioResponse,
)
def obtener_usuario(
    id_usuario: UUID, db: DbSession, usuario_actual: CurrentUser
) -> UsuarioResponse:
    return obtener_usuario_propio(id_usuario, db, usuario_actual)


@router.patch(
    "/{id_usuario}",
    response_model=UsuarioResponse,
)
def actualizar_usuario(
    id_usuario: UUID,
    datos: UsuarioUpdate,
    db: DbSession,
    usuario_actual: CurrentUser,
) -> UsuarioResponse:
    usuario = obtener_usuario_propio(id_usuario, db, usuario_actual)
    try:
        return crud.actualizar_usuario(db, usuario, datos)
    except IntegrityError as error:
        manejar_integridad_usuario(db, error, "actualizar")


@router.delete(
    "/{id_usuario}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def eliminar_usuario(
    id_usuario: UUID, db: DbSession, usuario_actual: CurrentUser
) -> Response:
    usuario = obtener_usuario_propio(id_usuario, db, usuario_actual)
    if db.scalar(
        select(Dashboard.id_dashboard)
        .where(Dashboard.id_usuario == id_usuario)
        .limit(1)
    ) is not None:
        raise HTTPException(
            status_code=409,
            detail="No se puede eliminar el usuario mientras tenga dashboards",
        )
    aplicaciones_sin_otro_usuario = db.scalar(
        select(UsuarioAplicacion.id_aplicacion)
        .where(
            UsuarioAplicacion.id_aplicacion.in_(
                select(UsuarioAplicacion.id_aplicacion).where(
                    UsuarioAplicacion.id_usuario == id_usuario
                )
            )
        )
        .group_by(UsuarioAplicacion.id_aplicacion)
        .having(func.count(UsuarioAplicacion.id_usuario) == 1)
        .limit(1)
    )
    if aplicaciones_sin_otro_usuario is not None:
        raise HTTPException(
            status_code=409,
            detail="No se puede eliminar el único usuario asociado a una aplicación",
        )
    try:
        crud.eliminar_usuario(db, usuario)
    except IntegrityError as error:
        manejar_integridad_usuario(db, error, "eliminar")
    return Response(status_code=status.HTTP_204_NO_CONTENT)
