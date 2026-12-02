from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.crud.dispositivo import (
    crear_dispositivo as crear_dispositivo_en_postgresql,
    listar_dispositivos as listar_desde_postgresql,
)
from app.db.session import get_db
from app.orm.usuario import Usuario
from app.schemas.dispositivo import DispositivoCreate, DispositivoResponse
from app.services.auth import usuario_actual
from app.services.access import obtener_aplicacion_autorizada
from app.services.http_errors import manejar_error_integridad

router = APIRouter(
    prefix="/aplicaciones/{idAplicacion}/dispositivos",
    tags=["dispositivos"],
    dependencies=[Depends(usuario_actual)],
)
DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[Usuario, Depends(usuario_actual)]


@router.post(
    "", response_model=DispositivoResponse, status_code=status.HTTP_201_CREATED
)
def crear_dispositivo(
    idAplicacion: UUID,
    datos: DispositivoCreate,
    db: DbSession,
    usuario: CurrentUser,
) -> DispositivoResponse:
    obtener_aplicacion_autorizada(db, usuario.id_usuario, idAplicacion)
    try:
        return crear_dispositivo_en_postgresql(db, idAplicacion, datos)
    except IntegrityError as error:
        manejar_error_integridad(
            db,
            error,
            recurso="el dispositivo",
            accion="crear",
            mensajes_restriccion={
                "uq_dispositivo_aplicacion_codigo": (
                    "Ya existe un dispositivo con ese código dentro de la aplicación. "
                    "Use un código técnico diferente."
                )
            },
        )


@router.get("", response_model=list[DispositivoResponse])
def listar_dispositivos(
    idAplicacion: UUID,
    db: DbSession,
    usuario: CurrentUser,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 100,
) -> list[DispositivoResponse]:
    obtener_aplicacion_autorizada(db, usuario.id_usuario, idAplicacion)
    return listar_desde_postgresql(db, idAplicacion, offset, limit)
