import base64
import hashlib
import hmac
import time
from uuid import UUID

from fastapi import Cookie, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.orm.usuario import Usuario


def _firma(contenido: str) -> str:
    return hmac.new(
        settings.auth_secret.encode(), contenido.encode(), hashlib.sha256
    ).hexdigest()


def crear_token_sesion(id_usuario: UUID) -> str:
    contenido = f"{id_usuario}:{int(time.time()) + settings.auth_session_seconds}"
    firmado = f"{contenido}:{_firma(contenido)}"
    return base64.urlsafe_b64encode(firmado.encode()).decode()


def leer_token_sesion(token: str) -> UUID:
    try:
        decodificado = base64.urlsafe_b64decode(token.encode()).decode()
        id_usuario, expiracion, firma = decodificado.split(":", 2)
        contenido = f"{id_usuario}:{expiracion}"
        if not hmac.compare_digest(firma, _firma(contenido)):
            raise ValueError
        if int(expiracion) < int(time.time()):
            raise ValueError
        return UUID(id_usuario)
    except (ValueError, UnicodeDecodeError):
        raise HTTPException(status_code=401, detail="Sesión inválida o expirada")


def usuario_actual(
    session_token: str | None = Cookie(default=None),
    db: Session = Depends(get_db),
) -> Usuario:
    if session_token is None:
        raise HTTPException(status_code=401, detail="No autenticado")
    usuario = db.get(Usuario, leer_token_sesion(session_token))
    if usuario is None or not usuario.estado:
        raise HTTPException(status_code=401, detail="Usuario inactivo o inexistente")
    return usuario
