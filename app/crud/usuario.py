from uuid import UUID

from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.orm.usuario import Usuario
from app.schemas.usuario import UsuarioCreate, UsuarioUpdate

password_hasher = PasswordHash.recommended()


def crear_usuario(db: Session, datos: UsuarioCreate) -> Usuario:
    usuario = Usuario(
        nombre=datos.nombre,
        correo=str(datos.correo),
        password_hash=password_hasher.hash(datos.password),
        estado=datos.estado,
    )
    db.add(usuario)
    db.commit()
    db.refresh(usuario)
    return usuario


def obtener_usuario(db: Session, id_usuario: UUID) -> Usuario | None:
    return db.get(Usuario, id_usuario)


def listar_usuarios(db: Session, offset: int = 0, limit: int = 100) -> list[Usuario]:
    consulta = select(Usuario).order_by(Usuario.fecha_creacion.desc()).offset(offset).limit(limit)
    return list(db.scalars(consulta).all())


def actualizar_usuario(db: Session, usuario: Usuario, datos: UsuarioUpdate) -> Usuario:
    cambios = datos.model_dump(exclude_unset=True)
    password = cambios.pop("password", None)
    for campo, valor in cambios.items():
        setattr(usuario, campo, str(valor) if campo == "correo" else valor)
    if password is not None:
        usuario.password_hash = password_hasher.hash(password)
    db.commit()
    db.refresh(usuario)
    return usuario


def eliminar_usuario(db: Session, usuario: Usuario) -> None:
    db.delete(usuario)
    db.commit()
