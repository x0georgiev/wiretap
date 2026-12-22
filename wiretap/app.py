from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import BackgroundTasks, FastAPI, Header, HTTPException, Request, status
from pydantic import ValidationError

from .config import Settings
from .models import Webhook
from .recorder import CallRecorder
from .signature import is_valid_signature
from .telnyx import TelnyxClient


def create_app(settings: Settings, telnyx: TelnyxClient | None = None) -> FastAPI:
    telnyx = telnyx or TelnyxClient(settings.telnyx_api_key.get_secret_value())
    recorder = CallRecorder(telnyx, settings.allowed_caller, settings.recordings_dir)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        settings.recordings_dir.mkdir(parents=True, exist_ok=True)
        async with telnyx:
            yield

    # The server is reachable from the internet, so it does not publish API docs.
    app = FastAPI(title="Wiretap", lifespan=lifespan, openapi_url=None)

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/webhooks/telnyx")
    async def telnyx_webhook(
        request: Request,
        background_tasks: BackgroundTasks,
        telnyx_signature_ed25519: Annotated[str, Header()] = "",
        telnyx_timestamp: Annotated[str, Header()] = "",
    ) -> None:
        body = await request.body()
        if not is_valid_signature(body, telnyx_signature_ed25519, telnyx_timestamp, settings.telnyx_public_key):
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid signature")
        try:
            webhook = Webhook.model_validate_json(body)
        except ValidationError as exc:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Unexpected webhook format") from exc
        # Reply first and do the work afterwards, because Telnyx resends slow webhooks.
        background_tasks.add_task(recorder.handle, webhook.data)

    return app
