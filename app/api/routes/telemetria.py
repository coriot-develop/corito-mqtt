from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect, status
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import SessionLocal
from app.db.session import get_db
from app.orm.aplicacion import Aplicacion
from app.orm.dispositivo import Dispositivo
from app.orm.telemetry_export import TelemetryExport
from app.orm.usuario import Usuario
from app.schemas.telemetria import HistoricoTelemetriaResponse
from app.schemas.telemetry_export import TelemetryExportCreate, TelemetryExportResponse
from app.services.access import obtener_aplicacion_autorizada
from app.services.realtime import telemetry_hub
from app.services.telemetry_query import consultar_historico
from app.services.telemetry_exports import _export_file_path
from app.services.auth import leer_token_sesion, usuario_actual

router = APIRouter(prefix="/telemetria", tags=["telemetria"])


@router.post(
    "/aplicaciones/{id_aplicacion}/exportaciones",
    response_model=TelemetryExportResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def crear_exportacion(
    id_aplicacion: UUID,
    datos: TelemetryExportCreate,
    db: Annotated[Session, Depends(get_db)],
    usuario: Annotated[Usuario, Depends(usuario_actual)],
) -> TelemetryExportResponse:
    aplicacion = obtener_aplicacion_autorizada(
        db, usuario.id_usuario, id_aplicacion
    )
    dispositivos: list[Dispositivo] = []
    codigos_dispositivo: list[str] = []
    if datos.id_dispositivos:
        dispositivos = list(
            db.scalars(
                select(Dispositivo).where(
                    Dispositivo.id_aplicacion == id_aplicacion,
                    Dispositivo.id_dispositivo.in_(datos.id_dispositivos),
                )
            ).all()
        )
        encontrados = {device.id_dispositivo for device in dispositivos}
        if encontrados != set(datos.id_dispositivos):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Todos los dispositivos deben pertenecer a la aplicación seleccionada.",
            )
        codigos_dispositivo = [device.codigo_dispositivo for device in dispositivos]

    exportacion = TelemetryExport(
        id_aplicacion=aplicacion.id_aplicacion,
        id_usuario=usuario.id_usuario,
        device_ids=[str(value) for value in datos.id_dispositivos],
        device_codes=codigos_dispositivo,
        sensors=datos.sensores,
        start_at=datos.desde,
        end_at=datos.hasta,
        status="PENDING",
    )
    db.add(exportacion)
    db.commit()
    db.refresh(exportacion)
    return TelemetryExportResponse.model_validate(exportacion).model_copy(
        update={"download_url": None}
    )


def _exportacion_autorizada(
    db: Session, usuario: Usuario, id_exportacion: UUID
) -> TelemetryExport:
    exportacion = db.get(TelemetryExport, id_exportacion)
    if exportacion is None:
        raise HTTPException(status_code=404, detail="Exportación no encontrada")
    obtener_aplicacion_autorizada(
        db, usuario.id_usuario, exportacion.id_aplicacion
    )
    return exportacion


@router.get(
    "/exportaciones/{id_exportacion}", response_model=TelemetryExportResponse
)
def obtener_estado_exportacion(
    id_exportacion: UUID,
    db: Annotated[Session, Depends(get_db)],
    usuario: Annotated[Usuario, Depends(usuario_actual)],
) -> TelemetryExportResponse:
    exportacion = _exportacion_autorizada(db, usuario, id_exportacion)
    resultado = TelemetryExportResponse.model_validate(exportacion)
    if exportacion.status == "COMPLETED":
        resultado.download_url = (
            f"{settings.api_prefix}/telemetria/exportaciones/"
            f"{id_exportacion}/download"
        )
    return resultado


@router.get("/exportaciones/{id_exportacion}/download")
def descargar_exportacion(
    id_exportacion: UUID,
    db: Annotated[Session, Depends(get_db)],
    usuario: Annotated[Usuario, Depends(usuario_actual)],
) -> FileResponse:
    exportacion = _exportacion_autorizada(db, usuario, id_exportacion)
    if exportacion.status == "EXPIRED":
        raise HTTPException(status_code=410, detail="El archivo de exportación expiró")
    if exportacion.status != "COMPLETED":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="La exportación aún no está lista para descargar",
        )
    path = _export_file_path(id_exportacion)
    if not path.is_file():
        raise HTTPException(status_code=410, detail="El archivo de exportación ya no está disponible")
    return FileResponse(
        path,
        media_type="text/csv; charset=utf-8",
        filename=f"coriot-export-{id_exportacion}.csv",
    )


@router.get("/historico", response_model=HistoricoTelemetriaResponse)
def obtener_historico(
    id_aplicacion: Annotated[UUID, Query()],
    id_dispositivo: Annotated[UUID, Query()],
    variable: Annotated[str, Query(min_length=1, max_length=100)],
    range: Annotated[
        Literal["1m", "5m", "15m", "30m", "1h", "3h", "6h", "12h", "24h", "7d", "30d"],
        Query(),
    ],
    db: Annotated[Session, Depends(get_db)],
    usuario: Annotated[Usuario, Depends(usuario_actual)],
) -> HistoricoTelemetriaResponse:
    aplicacion = obtener_aplicacion_autorizada(db, usuario.id_usuario, id_aplicacion)
    dispositivo = db.get(Dispositivo, id_dispositivo)
    if dispositivo is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Dispositivo no encontrado")
    if dispositivo.id_aplicacion != id_aplicacion:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="El dispositivo no pertenece a la aplicación consultada.",
        )
    try:
        return consultar_historico(
            aplicacion.codigo_aplicacion,
            str(id_dispositivo),
            variable,
            range,
        )
    except Exception as error:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="No fue posible consultar el histórico en InfluxDB. Intente nuevamente.",
        ) from error


@router.websocket("/stream")
async def telemetria_stream(websocket: WebSocket) -> None:
    token = websocket.cookies.get("session_token")
    if token is None:
        await websocket.close(code=4401, reason="No autenticado")
        return
    try:
        id_usuario = leer_token_sesion(token)
    except HTTPException:
        await websocket.close(code=4401, reason="Sesión inválida o expirada")
        return
    with SessionLocal() as db:
        usuario = db.get(Usuario, id_usuario)
        if usuario is None or not usuario.estado:
            await websocket.close(code=4401, reason="Usuario inactivo o inexistente")
            return

    await telemetry_hub.connect(websocket, id_usuario)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        await telemetry_hub.disconnect(websocket)
