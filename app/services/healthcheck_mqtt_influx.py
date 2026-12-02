import json
import os
import time
from pathlib import Path


def evaluate(state: dict, now: float | None = None) -> tuple[str, str]:
    now = now or time.time()
    threshold = int(
        state.get(
            "unhealthy_after_seconds",
            os.getenv("MQTT_HEALTH_UNHEALTHY_SECONDS", "120"),
        )
    )
    heartbeat = float(state.get("heartbeat", 0))
    if not heartbeat or now - heartbeat > threshold:
        return "unhealthy", "heartbeat ausente o vencido"

    backlog = int(state.get("queue_size", 0)) + int(state.get("pending", 0))
    last_progress = state.get("last_processed") or state.get("started_at") or heartbeat
    last_received = state.get("last_received")
    if backlog and last_received and now - float(last_progress) > threshold:
        return "unhealthy", "hay mensajes pendientes sin progreso dentro del límite"
    if not state.get("connected"):
        return "degraded", "MQTT está reconectando"
    if backlog:
        return "degraded", f"hay {backlog} mensajes en cola o pendientes"
    return "healthy", "conectado y sin mensajes pendientes"


def main() -> None:
    path = Path(os.getenv("MQTT_HEALTH_PATH", "/app/data/consumer_health.json"))
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
        status, detail = evaluate(state)
    except Exception as error:
        raise SystemExit(f"unhealthy: no se pudo leer el estado: {error}") from error
    print(f"{status}: {detail}")
    if status == "unhealthy":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
