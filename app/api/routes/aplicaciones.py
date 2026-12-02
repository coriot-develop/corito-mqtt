from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.crud import aplicacion as crud
from app.db.session import get_db
from app.schemas.aplicacion import AplicacionCreate, AplicacionResponse
from app.services.auth import usuario_actual
from app.orm.usuario import Usuario
from app.orm.dispositivo import Dispositivo
from app.schemas.telemetria import VariableTelemetriaResponse
from app.services.access import obtener_aplicacion_autorizada
from app.services.http_errors import manejar_error_integridad
from app.services.telemetry_query import consultar_variables_aplicacion

router = APIRouter(
    prefix="/aplicaciones",
    tags=["aplicaciones"],
    dependencies=[Depends(usuario_actual)],
)
DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[Usuario, Depends(usuario_actual)]


@router.post("", response_model=AplicacionResponse, status_code=status.HTTP_201_CREATED)
def crear_aplicacion(
    datos: AplicacionCreate, db: DbSession, usuario: CurrentUser
) -> AplicacionResponse:
    try:
        return crud.crear_aplicacion(db, usuario.id_usuario, datos)
    except IntegrityError as error:
        manejar_error_integridad(
            db,
            error,
            recurso="la aplicación",
            accion="crear",
            mensajes_restriccion={
                "aplicaciones_codigoAplicacion_key": (
                    "El código de aplicación ya existe. Use un codigoAplicacion diferente."
                ),
                "usuario_aplicacion_idUsuario_fkey": (
                    "No se puede crear la aplicación: el usuario autenticado ya no existe. Inicie sesión nuevamente."
                ),
            },
        )


@router.get("", response_model=list[AplicacionResponse])
def listar_aplicaciones(
    db: DbSession,
    usuario: CurrentUser,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 100,
) -> list[AplicacionResponse]:
    return crud.listar_aplicaciones(db, usuario.id_usuario, offset, limit)


@router.get(
    "/{idAplicacion}/variables",
    response_model=list[VariableTelemetriaResponse],
)
def listar_variables_medidas(
    idAplicacion: UUID,
    db: DbSession,
    usuario: CurrentUser,
) -> list[VariableTelemetriaResponse]:
    aplicacion = obtener_aplicacion_autorizada(
        db, usuario.id_usuario, idAplicacion
    )
    dispositivos = db.scalars(
        select(Dispositivo).where(
            Dispositivo.id_aplicacion == idAplicacion,
            Dispositivo.tipo_dispositivo == "SENSOR",
        )
    ).all()
    try:
        return consultar_variables_aplicacion(
            aplicacion.codigo_aplicacion, dispositivos
        )
    except Exception as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=(
                "No fue posible consultar las variables en InfluxDB. "
                "Intente nuevamente en unos segundos."
            ),
        ) from error
