from collections.abc import Generator
from dataclasses import dataclass
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.db.session import engine, get_db
from app.main import app
from app.orm.aplicacion import Aplicacion
from app.orm.dashboard import Dashboard
from app.orm.dispositivo import Dispositivo
from app.orm.usuario import Usuario, UsuarioAplicacion
from app.services.auth import crear_token_sesion


@dataclass
class DatosPrueba:
    propietario: Usuario
    otro: Usuario
    libre: Usuario
    aplicacion: Aplicacion
    aplicacion_ajena: Aplicacion
    dispositivo: Dispositivo
    dispositivo_ajeno: Dispositivo
    dashboard: Dashboard
    dashboard_ajeno: Dashboard


@pytest.fixture
def contexto_http() -> Generator[tuple[TestClient, Session, DatosPrueba], None, None]:
    conexion = engine.connect()
    transaccion = conexion.begin()
    fabrica = sessionmaker(
        bind=conexion,
        expire_on_commit=False,
        join_transaction_mode="create_savepoint",
    )
    db = fabrica()

    propietario = Usuario(
        id_usuario=uuid4(), nombre="Propietario", correo=f"owner-{uuid4()}",
        password_hash="hash", estado=True
    )
    otro = Usuario(
        id_usuario=uuid4(), nombre="Usuario ajeno", correo=f"other-{uuid4()}",
        password_hash="hash", estado=True
    )
    libre = Usuario(
        id_usuario=uuid4(), nombre="Usuario libre", correo=f"free-{uuid4()}",
        password_hash="hash", estado=True
    )
    aplicacion = Aplicacion(
        id_aplicacion=uuid4(), codigo_aplicacion=f"app-{uuid4()}",
        nombre="Aplicación propia", estado=True
    )
    aplicacion_ajena = Aplicacion(
        id_aplicacion=uuid4(), codigo_aplicacion=f"app-{uuid4()}",
        nombre="Aplicación ajena", estado=True
    )
    db.add_all([propietario, otro, libre, aplicacion, aplicacion_ajena])
    db.flush()
    db.add_all([
        UsuarioAplicacion(
            id_usuario=propietario.id_usuario,
            id_aplicacion=aplicacion.id_aplicacion,
        ),
        UsuarioAplicacion(
            id_usuario=otro.id_usuario,
            id_aplicacion=aplicacion_ajena.id_aplicacion,
        ),
    ])
    dispositivo = Dispositivo(
        id_dispositivo=uuid4(), id_aplicacion=aplicacion.id_aplicacion,
        codigo_dispositivo="device-owner", nombre="Dispositivo propio",
        tipo_dispositivo="ACTUADOR", estado=True
    )
    dispositivo_ajeno = Dispositivo(
        id_dispositivo=uuid4(), id_aplicacion=aplicacion_ajena.id_aplicacion,
        codigo_dispositivo="device-other", nombre="Dispositivo ajeno",
        tipo_dispositivo="ACTUADOR", estado=True
    )
    db.add_all([dispositivo, dispositivo_ajeno])
    db.flush()
    dashboard = Dashboard(
        id_dashboard=uuid4(), id_usuario=propietario.id_usuario,
        id_aplicacion=aplicacion.id_aplicacion, nombre="Dashboard propio"
    )
    dashboard_ajeno = Dashboard(
        id_dashboard=uuid4(), id_usuario=otro.id_usuario,
        id_aplicacion=aplicacion_ajena.id_aplicacion, nombre="Dashboard ajeno"
    )
    db.add_all([dashboard, dashboard_ajeno])
    db.commit()

    def db_pruebas():
        yield db

    app.dependency_overrides[get_db] = db_pruebas
    with TestClient(app) as cliente:
        datos = DatosPrueba(
            propietario, otro, libre, aplicacion, aplicacion_ajena,
            dispositivo, dispositivo_ajeno, dashboard, dashboard_ajeno
        )
        yield cliente, db, datos

    app.dependency_overrides.clear()
    db.close()
    transaccion.rollback()
    conexion.close()


def autenticar(cliente: TestClient, id_usuario: UUID) -> None:
    cliente.cookies.set("session_token", crear_token_sesion(id_usuario))
