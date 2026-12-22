import asyncio
import uuid
from pathlib import Path
from typing import Self

import httpx

from .models import AudioUrls

API_URL = "https://api.telnyx.com/v2"
MAX_ATTEMPTS = 4
AUDIO_NOT_STARTED = "90020"  # Telnyx error code: the call is answered but has no audio yet


class TelnyxError(Exception):
    """Telnyx refused a command or could not be reached."""


class TelnyxClient:
    """A small client for the Telnyx call control and recordings APIs."""

    def __init__(
        self, api_key: str, *, retry_delay: float = 0.5, transport: httpx.AsyncBaseTransport | None = None
    ) -> None:
        self._retry_delay = retry_delay
        self._api = httpx.AsyncClient(
            base_url=API_URL, headers={"Authorization": f"Bearer {api_key}"}, timeout=10, transport=transport
        )
        # Recordings are stored on another host, which must never receive the API key.
        self._files = httpx.AsyncClient(timeout=60, transport=transport)

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(self, *_: object) -> None:
        await self._api.aclose()
        await self._files.aclose()

    async def answer(self, call_id: str) -> None:
        await self._command(call_id, "answer")

    async def reject(self, call_id: str) -> None:
        await self._command(call_id, "reject", cause="CALL_REJECTED")

    async def hang_up(self, call_id: str) -> None:
        await self._command(call_id, "hangup")

    async def start_recording(self, call_id: str) -> None:
        await self._command(call_id, "record_start", format="wav", channels="single")

    async def download_recording(self, recording_id: str, url: str | None, target: Path) -> None:
        """Save a recording, fetching a new link if the given one is missing or has expired."""
        error: Exception | None = None
        for attempt in range(MAX_ATTEMPTS):
            await asyncio.sleep(self._retry_delay * attempt)
            try:
                if attempt or not url:
                    url = await self._recording_url(recording_id)
                await self._download(url, target)
                return
            except (httpx.HTTPError, TelnyxError) as exc:
                error = exc
        raise TelnyxError(f"could not download recording {recording_id}") from error

    async def _command(self, call_id: str, action: str, **params: str) -> None:
        # Reusing the command ID lets Telnyx ignore a retry of a command it already ran.
        body = {**params, "command_id": str(uuid.uuid4())}
        error = ""
        for attempt in range(MAX_ATTEMPTS):
            await asyncio.sleep(self._retry_delay * attempt)
            try:
                response = await self._api.post(f"/calls/{call_id}/actions/{action}", json=body)
            except httpx.TransportError as exc:
                error = repr(exc)
                continue
            if response.is_success:
                return
            error = f"HTTP {response.status_code} {response.text}"
            if response.is_client_error and AUDIO_NOT_STARTED not in response.text:
                break
        raise TelnyxError(f"{action} failed: {error}")

    async def _recording_url(self, recording_id: str) -> str:
        response = await self._api.get(f"/recordings/{recording_id}")
        response.raise_for_status()
        urls = AudioUrls.model_validate(response.json()["data"]["download_urls"])
        if not urls.wav:
            raise TelnyxError("the recording has no WAV file")
        return urls.wav

    async def _download(self, url: str, target: Path) -> None:
        # Rename only when complete, so an interrupted download never looks like a finished one.
        partial = target.with_suffix(".part")
        async with self._files.stream("GET", url) as response:
            response.raise_for_status()
            with partial.open("wb") as file:
                async for chunk in response.aiter_bytes():
                    file.write(chunk)
        partial.rename(target)
