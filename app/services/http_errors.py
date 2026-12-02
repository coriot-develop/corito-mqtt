from collections.abc import Mapping

from fastapi import HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session


UNIQUE_VIOLATION = "23505"
FOREIGN_KEY_VIOLATION = "23503"
NOT_NULL_VIOLATION = "23502"
CHECK_VIOLATION = "23514"


def _datos_postgresql(error: IntegrityError) -> tuple[str | None, str | None]:
    original = error.orig
    codigo = getattr(original, "sqlstate", None)
    diagnostico = getattr(original, "diag", None)
    restriccion = getattr(diagnostico, "constraint_name", None)
    return codigo, restriccion


def manejar_error_integridad(
    db: Session,
    error: IntegrityError,
    *,
    recurso: str,
    accion: str,
    mensajes_restriccion: Mapping[str, str] | None = None,
) -> None:
    """Traduce únicamente violaciones PostgreSQL conocidas a errores HTTP."""
    db.rollback()
    codigo, restriccion = _datos_postgresql(error)
    mensaje_especifico = (mensajes_restriccion or {}).get(restriccion or "")

    if codigo == UNIQUE_VIOLATION:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=mensaje_especifico
            or f"No se puede {accion} {recurso}: existe otro registro con los mismos valores únicos.",
        )
    if codigo == FOREIGN_KEY_VIOLATION:
        if accion == "eliminar":
            mensaje = (
                mensaje_especifico
                or f"No se puede eliminar {recurso}: tiene recursos relacionados. Elimínelos o desvincúlelos primero."
            )
        else:
            mensaje = (
                mensaje_especifico
                or f"No se puede {accion} {recurso}: una referencia relacionada no existe o dejó de estar disponible."
            )
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=mensaje)
    if codigo == NOT_NULL_VIOLATION:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=mensaje_especifico
            or f"No se puede {accion} {recurso}: falta un campo obligatorio.",
        )
    if codigo == CHECK_VIOLATION:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=mensaje_especifico
            or f"No se puede {accion} {recurso}: los datos incumplen una regla de validación.",
        )

    # Un error de base no identificado es un fallo interno y no debe disfrazarse.
    raise error
