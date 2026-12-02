from fastapi import APIRouter

from app.api.routes.aplicaciones import router as aplicaciones_router
from app.api.routes.auth import router as auth_router
from app.api.routes.dashboards import router as dashboards_router
from app.api.routes.dispositivo_edicion import router as dispositivo_edicion_router
from app.api.routes.dispositivos import router as dispositivos_router
from app.api.routes.health import router as health_router
from app.api.routes.temporizadores import router as temporizadores_router
from app.api.routes.usuarios import router as usuarios_router
from app.api.routes.telemetria import router as telemetria_router

api_router = APIRouter()
api_router.include_router(aplicaciones_router)
api_router.include_router(auth_router)
api_router.include_router(dashboards_router)
api_router.include_router(dispositivo_edicion_router)
api_router.include_router(dispositivos_router)
api_router.include_router(health_router)
api_router.include_router(temporizadores_router)
api_router.include_router(usuarios_router)
api_router.include_router(telemetria_router)
