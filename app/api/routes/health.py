from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.services.health import comprobar_dependencias

router = APIRouter(prefix="/health", tags=["health"])


@router.get("", response_model=None)
def health_check() -> dict | JSONResponse:
    servicios = comprobar_dependencias()
    postgresql_disponible = servicios["postgresql"]["status"] == "ok"
    dependencias_disponibles = all(
        servicio["status"] == "ok" for servicio in servicios.values()
    )
    contenido = {
        "status": "ok" if dependencias_disponibles else "degraded",
        "services": servicios,
    }
    if not postgresql_disponible:
        contenido["status"] = "unhealthy"
        return JSONResponse(status_code=503, content=contenido)
    return contenido
