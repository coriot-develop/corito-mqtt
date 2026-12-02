import asyncio
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI

from app.api.router import api_router
from app.core.config import settings
from app.services.realtime import redis_telemetry_listener


@asynccontextmanager
async def lifespan(_: FastAPI):
    listener_task = asyncio.create_task(redis_telemetry_listener.run())
    try:
        yield
    finally:
        listener_task.cancel()
        with suppress(asyncio.CancelledError):
            await listener_task

app = FastAPI(
    title=settings.app_name,
    debug=settings.debug,
    version="0.1.0",
    lifespan=lifespan,
)

app.include_router(api_router, prefix=settings.api_prefix)
