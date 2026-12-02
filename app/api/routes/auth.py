from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response
from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.orm.usuario import Usuario
from app.schemas.auth import LoginRequest
from app.schemas.usuario import UsuarioResponse
from app.services.auth import crear_token_sesion, usuario_actual

router = APIRouter(prefix="/auth", tags=["auth"])
DbSession = Annotated[Session, Depends(get_db)]
password_hasher = PasswordHash.recommended()


@router.post("/login", response_model=UsuarioResponse)
def login(datos: LoginRequest, response: Response, db: DbSession) -> Usuario:
    usuario = db.scalar(select(Usuario).where(Usuario.correo == datos.correo))
    if (
        usuario is None
        or not usuario.estado
        or not password_hasher.verify(datos.password, usuario.password_hash)
    ):
        raise HTTPException(status_code=401, detail="Usuario o contraseña incorrectos")

    response.set_cookie(
        key="session_token",
        value=crear_token_sesion(usuario.id_usuario),
        max_age=settings.auth_session_seconds,
        httponly=True,
        secure=settings.auth_cookie_secure,
        samesite="lax",
        path="/",
    )
    return usuario


@router.get("/me", response_model=UsuarioResponse)
def me(usuario: Annotated[Usuario, Depends(usuario_actual)]) -> Usuario:
    return usuario
