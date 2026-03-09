from typing import Literal

from pydantic import BaseModel, Field, field_validator


class EventPayload(BaseModel):
    msg_id: str = Field(..., min_length=1)
    type: Literal["AVM"]
    nodes: list[int]
    event_ts: str | None = None
    origin: int | None = None
    lat: float | None = None
    lon: float | None = None
    battery_v: float | None = None
    raw: str | None = None

    @field_validator("nodes")
    @classmethod
    def validate_nodes(cls, value: list[int]) -> list[int]:
        if len(value) < 2:
            raise ValueError("nodes must contain at least 2 integers")
        return value


class TestAlertRequest(BaseModel):
    msg_id: str | None = None
    nodes: list[int] = Field(default_factory=lambda: [1, 3])
    event_ts: str | None = None
    origin: int | None = None
    lat: float | None = None
    lon: float | None = None
    battery_v: float | None = None
    raw: str | None = None

    @field_validator("nodes")
    @classmethod
    def validate_nodes(cls, value: list[int]) -> list[int]:
        if len(value) < 2:
            raise ValueError("nodes must contain at least 2 integers")
        return value


class ProcessResult(BaseModel):
    status: str
    msg_id: str | None = None
    detail: str | None = None
    document_id: str | None = None
    telegram_status: str | None = None
