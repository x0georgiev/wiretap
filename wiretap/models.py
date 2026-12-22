"""The parts of Telnyx's webhook and API payloads that Wiretap uses."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class Event(BaseModel):
    event_type: str
    payload: dict[str, Any]


class Webhook(BaseModel):
    data: Event


class Call(BaseModel):
    call_control_id: str


class IncomingCall(Call):
    direction: str
    caller: str | None = Field(default=None, alias="from")


class AudioUrls(BaseModel):
    wav: str | None = None


class SavedRecording(BaseModel):
    recording_id: str
    recording_started_at: datetime
    recording_urls: AudioUrls
