from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.orm.temporizador_dispositivo import TemporizadorDispositivo
from app.schemas.temporizador_dispositivo import TemporizadorCreate, TemporizadorUpdate


def crear_temporizador(
    db: Session, id_dispositivo: UUID, datos: TemporizadorCreate
) -> TemporizadorDispositivo:
    temporizador = TemporizadorDispositivo(
        id_dispositivo=id_dispositivo,
        **datos.model_dump(by_alias=False),
    )
    db.add(temporizador)
    db.flush()
    return temporizador


def listar_temporizadores(
    db: Session, id_dispositivo: UUID, offset: int, limit: int
) -> list[TemporizadorDispositivo]:
    consulta = (
        select(TemporizadorDispositivo)
        .where(TemporizadorDispositivo.id_dispositivo == id_dispositivo)
        .order_by(TemporizadorDispositivo.hora_inicio)
        .offset(offset)
        .limit(limit)
    )
    return list(db.scalars(consulta).all())


def obtener_temporizador(
    db: Session, id_dispositivo: UUID, id_temporizador: UUID
) -> TemporizadorDispositivo | None:
    return db.scalar(
        select(TemporizadorDispositivo).where(
            TemporizadorDispositivo.id_temporizador == id_temporizador,
            TemporizadorDispositivo.id_dispositivo == id_dispositivo,
        )
    )


def actualizar_temporizador(
    db: Session, temporizador: TemporizadorDispositivo, datos: TemporizadorUpdate
) -> TemporizadorDispositivo:
    for campo, valor in datos.model_dump(exclude_unset=True, by_alias=False).items():
        setattr(temporizador, campo, valor)
    db.flush()
    return temporizador


def eliminar_temporizador(
    db: Session, temporizador: TemporizadorDispositivo
) -> None:
    db.delete(temporizador)
    db.flush()
