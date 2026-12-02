from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.crud.dispositivo import actualizar_dispositivo, eliminar_dispositivo
from app.db.session import get_db
from app.orm.dispositivo import Dispositivo
from app.orm.usuario import Usuario
from app.schemas.dispositivo import DispositivoResponse, DispositivoUpdate
from app.services.auth import usuario_actual
from app.services.access import obtener_dispositivo_autorizado
from app.services.http_errors import manejar_error_integridad

router = APIRouter(
    prefix="/dispositivos",
    tags=["dispositivos"],
    dependencies=[Depends(usuario_actual)],
)
DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[Usuario, Depends(usuario_actual)]


@router.patch("/{idDispositivo}", response_model=DispositivoResponse)
def editar_dispositivo(
    idDispositivo: UUID, datos: DispositivoUpdate, db: DbSession, usuario: CurrentUser
) -> DispositivoResponse:
    dispositivo = obtener_dispositivo_autorizado(db, usuario.id_usuario, idDispositivo)
    try:
        return actualizar_dispositivo(
            db, dispositivo, datos.nombre, datos.tipo_dispositivo
        )
    except IntegrityError as error:
        manejar_error_integridad(
            db, error, recurso="el dispositivo", accion="actualizar"
        )


@router.delete("/{idDispositivo}", status_code=status.HTTP_204_NO_CONTENT)
def borrar_dispositivo(
    idDispositivo: UUID, db: DbSession, usuario: CurrentUser
) -> Response:
    dispositivo = obtener_dispositivo_autorizado(
        db, usuario.id_usuario, idDispositivo
    )
    try:
        eliminar_dispositivo(db, dispositivo)
    except IntegrityError as error:
        manejar_error_integridad(
            db,
            error,
            recurso="el dispositivo",
            accion="eliminar",
            mensajes_restriccion={
                "dashboard_dispositivo_idDispositivo_fkey": (
                    "El dispositivo está agregado a un dashboard. "
                    "Retírelo del dashboard antes de eliminarlo."
                ),
                "dashboard_componente_idDispositivo_fkey": (
                    "El dispositivo es usado por un componente de dashboard. "
                    "Elimine o reasigne el componente antes de eliminarlo."
                ),
            },
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
