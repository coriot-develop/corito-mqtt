from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.crud import temporizador_dispositivo as crud
from app.db.session import get_db
from app.orm.dispositivo import Dispositivo
from app.orm.usuario import Usuario
from app.schemas.temporizador_dispositivo import (
    TemporizadorCreate,
    TemporizadorResponse,
    TemporizadorUpdate,
)
from app.services.auth import usuario_actual
from app.services.access import obtener_dispositivo_autorizado
from app.services.http_errors import manejar_error_integridad
from app.services.device_commands import crear_comando, reintentar_comando

router = APIRouter(
    prefix="/dispositivos/{idDispositivo}/temporizadores",
    tags=["temporizadores"],
    dependencies=[Depends(usuario_actual)],
)
DbSession = Annotated[Session, Depends(get_db)]
CurrentUser = Annotated[Usuario, Depends(usuario_actual)]


def manejar_integridad_temporizador(
    db: Session, error: IntegrityError, accion: str
) -> None:
    manejar_error_integridad(
        db,
        error,
        recurso="el temporizador",
        accion=accion,
        mensajes_restriccion={
            "temporizador_dispositivo_idDispositivo_fkey": (
                "El dispositivo del temporizador ya no existe. Recargue sus dispositivos e inténtelo nuevamente."
            ),
            "ck_temporizador_duracion_positiva": (
                "duracionSegundos debe ser mayor que cero."
            ),
            "ck_temporizador_dias_semana": (
                "diasSemana debe contener al menos un día válido entre 1 y 7."
            ),
            "ck_temporizador_intervalo_positivo": (
                "intervalSeconds debe ser null o mayor que cero."
            ),
        },
    )


def buscar_temporizador(
    db: Session, id_dispositivo: UUID, id_temporizador: UUID
):
    temporizador = crud.obtener_temporizador(db, id_dispositivo, id_temporizador)
    if temporizador is None:
        raise HTTPException(status_code=404, detail="Temporizador no encontrado")
    return temporizador


@router.post("", response_model=TemporizadorResponse, status_code=status.HTTP_201_CREATED)
def crear_temporizador(
    idDispositivo: UUID, datos: TemporizadorCreate, db: DbSession, usuario: CurrentUser
) -> TemporizadorResponse:
    dispositivo = obtener_dispositivo_autorizado(
        db, usuario.id_usuario, idDispositivo
    )
    if dispositivo.tipo_dispositivo != "ACTUADOR":
        raise HTTPException(
            status_code=409,
            detail=(
                "El dispositivo seleccionado es un SENSOR. "
                "Los temporizadores solo pueden asignarse a ACTUADORES."
            ),
        )
    try:
        temporizador = crud.crear_temporizador(db, idDispositivo, datos)
        crear_comando(db, temporizador, "upsert")
        db.commit()
        db.refresh(temporizador)
        return temporizador
    except IntegrityError as error:
        manejar_integridad_temporizador(db, error, "crear")


@router.get("", response_model=list[TemporizadorResponse])
def listar_temporizadores(
    idDispositivo: UUID,
    db: DbSession,
    usuario: CurrentUser,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 100,
) -> list[TemporizadorResponse]:
    obtener_dispositivo_autorizado(db, usuario.id_usuario, idDispositivo)
    return crud.listar_temporizadores(db, idDispositivo, offset, limit)


@router.patch("/{idTemporizador}", response_model=TemporizadorResponse)
def editar_temporizador(
    idDispositivo: UUID,
    idTemporizador: UUID,
    datos: TemporizadorUpdate,
    db: DbSession,
    usuario: CurrentUser,
) -> TemporizadorResponse:
    obtener_dispositivo_autorizado(db, usuario.id_usuario, idDispositivo)
    temporizador = buscar_temporizador(db, idDispositivo, idTemporizador)
    try:
        temporizador = crud.actualizar_temporizador(db, temporizador, datos)
        crear_comando(db, temporizador, "upsert")
        db.commit()
        db.refresh(temporizador)
        return temporizador
    except IntegrityError as error:
        manejar_integridad_temporizador(db, error, "actualizar")


@router.delete("/{idTemporizador}", status_code=status.HTTP_204_NO_CONTENT)
def eliminar_temporizador(
    idDispositivo: UUID, idTemporizador: UUID, db: DbSession, usuario: CurrentUser
) -> Response:
    obtener_dispositivo_autorizado(db, usuario.id_usuario, idDispositivo)
    temporizador = buscar_temporizador(db, idDispositivo, idTemporizador)
    try:
        crear_comando(db, temporizador, "delete")
        db.flush()
        crud.eliminar_temporizador(db, temporizador)
        db.commit()
    except IntegrityError as error:
        manejar_integridad_temporizador(db, error, "eliminar")
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{idTemporizador}/retry",
    response_model=TemporizadorResponse,
)
def reintentar_sincronizacion(
    idDispositivo: UUID,
    idTemporizador: UUID,
    db: DbSession,
    usuario: CurrentUser,
) -> TemporizadorResponse:
    obtener_dispositivo_autorizado(db, usuario.id_usuario, idDispositivo)
    temporizador = buscar_temporizador(db, idDispositivo, idTemporizador)
    if not reintentar_comando(db, temporizador):
        raise HTTPException(
            status_code=409,
            detail="El temporizador no tiene un comando fallido para reintentar.",
        )
    db.commit()
    db.refresh(temporizador)
    return temporizador
