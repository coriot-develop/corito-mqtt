import asyncio
from uuid import uuid4

from app.schemas.telemetry_event import TelemetryEvent
from app.services import realtime


class FakeWebSocket:
    def __init__(self):
        self.accepted = False
        self.messages = []

    async def accept(self):
        self.accepted = True

    async def send_json(self, payload):
        self.messages.append(payload)


def test_hub_entrega_solo_a_usuario_con_acceso(monkeypatch):
    async def scenario():
        hub = realtime.TelemetryHub()
        authorized_user = uuid4()
        other_user = uuid4()
        authorized_socket = FakeWebSocket()
        other_socket = FakeWebSocket()
        await hub.connect(authorized_socket, authorized_user)
        await hub.connect(other_socket, other_user)
        monkeypatch.setattr(
            realtime,
            "usuarios_con_acceso",
            lambda _application, _users: {authorized_user},
        )
        event = TelemetryEvent(
            id_aplicacion=uuid4(),
            id_dispositivo=uuid4(),
            device_code="NODE-001",
            tipo_datos="agua_calidad",
            timestamp="2026-08-11T23:31:48Z",
            measurements={"water_ph": 7.21},
        )
        delivered = await hub.broadcast(event)
        assert delivered == 1
        assert authorized_socket.messages[0]["measurements"] == {"water_ph": 7.21}
        assert other_socket.messages == []

    asyncio.run(scenario())
