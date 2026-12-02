import secrets

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.orm.aplicacion import Aplicacion
from app.orm.usuario import UsuarioAplicacion
from app.schemas.aplicacion import AplicacionCreate


def crear_aplicacion(db: Session, id_usuario, datos: AplicacionCreate) -> Aplicacion:
    codigo_proporcionado = datos.codigo_aplicacion
    campos = datos.model_dump(exclude={"codigo_aplicacion"})
    for _ in range(5):
        aplicacion = Aplicacion(
            codigo_aplicacion=codigo_proporcionado or secrets.token_hex(6).upper(),
            **campos,
        )
        db.add(aplicacion)
        try:
            db.flush()
            db.add(
                UsuarioAplicacion(
                    id_usuario=id_usuario, id_aplicacion=aplicacion.id_aplicacion
                )
            )
            db.commit()
            db.refresh(aplicacion)
            return aplicacion
        except IntegrityError as error:
            db.rollback()
            restriccion = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
            if codigo_proporcionado or restriccion != "aplicaciones_codigoAplicacion_key":
                raise
    raise RuntimeError("No fue posible generar un código de aplicación único")


def listar_aplicaciones(
    db: Session, id_usuario, offset: int, limit: int
) -> list[Aplicacion]:
    consulta = (
        select(Aplicacion)
        .join(
            UsuarioAplicacion,
            UsuarioAplicacion.id_aplicacion == Aplicacion.id_aplicacion,
        )
        .where(UsuarioAplicacion.id_usuario == id_usuario)
        .order_by(Aplicacion.fecha_creacion.desc())
        .offset(offset)
        .limit(limit)
    )
    return list(db.scalars(consulta).all())
