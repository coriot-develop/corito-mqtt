from unittest.mock import Mock

import pytest
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError

from app.services.http_errors import manejar_error_integridad


class Diagnostico:
    def __init__(self, restriccion: str):
        self.constraint_name = restriccion


class ErrorPostgresql(Exception):
    def __init__(self, codigo: str, restriccion: str):
        self.sqlstate = codigo
        self.diag = Diagnostico(restriccion)


@pytest.mark.parametrize(
    ("codigo", "accion", "esperado"),
    [
        ("23505", "crear", 409),
        ("23503", "crear", 409),
        ("23503", "eliminar", 409),
        ("23502", "crear", 422),
        ("23514", "actualizar", 422),
    ],
)
def test_clasifica_integridad_postgresql(codigo, accion, esperado):
    db = Mock()
    error = IntegrityError(
        "sentencia", {}, ErrorPostgresql(codigo, "restriccion_prueba")
    )
    with pytest.raises(HTTPException) as capturado:
        manejar_error_integridad(
            db, error, recurso="el recurso", accion=accion
        )
    assert capturado.value.status_code == esperado
    db.rollback.assert_called_once()


def test_no_oculta_error_interno_desconocido():
    db = Mock()
    error = IntegrityError(
        "sentencia", {}, ErrorPostgresql("XX000", "restriccion_desconocida")
    )
    with pytest.raises(IntegrityError):
        manejar_error_integridad(
            db, error, recurso="el recurso", accion="crear"
        )
    db.rollback.assert_called_once()
