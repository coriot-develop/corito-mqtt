from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field


class CommandResponsePayload(BaseModel):
    protocol_version: Literal[1]
    command_id: UUID
    pump_code: str = Field(min_length=1, max_length=100)
    status: Literal["received", "applied", "rejected", "error"]
    timestamp: int = Field(ge=0)
