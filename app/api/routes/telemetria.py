from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, WebSocket, WebSocketDisconnect, status
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.db.session import get_db
from app.orm.dispositivo import Dispositivo
from app.orm.usuario import Usuario
from app.schemas.telemetria import HistoricoTelemetriaResponse
from app.services.access import obtener_aplicacion_autorizada
from app.services.auth import leer_token_sesion
from app.services.auth import usuario_actual
from app.services.realtime import telemetry_hub
from app.services.telemetry_query import consultar_historico

router = APIRouter(prefix="/telemetria", tags=["telemetria"])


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
