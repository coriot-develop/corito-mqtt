from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.orm.dispositivo import Dispositivo
from app.schemas.dispositivo import DispositivoCreate


def crear_dispositivo(
    db: Session, id_aplicacion: UUID, datos: DispositivoCreate
) -> Dispositivo:
    actuador = Dispositivo(
        id_aplicacion=id_aplicacion,
        codigo_dispositivo=datos.codigo_dispositivo.strip(),
        nombre=" ".join(datos.nombre.split()),
        tipo_dispositivo=datos.tipo_dispositivo,
        estado=datos.estado,
    )
    db.add(actuador)
    db.commit()
    db.refresh(actuador)
    return actuador


def listar_dispositivos(
    db: Session,
    id_aplicacion: UUID,
    offset: int = 0,
    limit: int = 100,
) -> list[Dispositivo]:
    consulta = (
        select(Dispositivo)
        .where(Dispositivo.id_aplicacion == id_aplicacion)
        .order_by(Dispositivo.fecha_registro.desc())
    )
    return list(db.scalars(consulta.offset(offset).limit(limit)).all())


def actualizar_dispositivo(
    db: Session, dispositivo: Dispositivo, nombre: str | None,
    tipo_dispositivo: str | None,
) -> Dispositivo:
    if nombre is not None:
        dispositivo.nombre = " ".join(nombre.split())
    if tipo_dispositivo is not None:
        dispositivo.tipo_dispositivo = tipo_dispositivo
    db.commit()
    db.refresh(dispositivo)
    return dispositivo


def eliminar_dispositivo(db: Session, dispositivo: Dispositivo) -> None:
    db.delete(dispositivo)
    db.commit()
