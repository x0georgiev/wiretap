import logging
from pathlib import Path

from .models import Call, Event, IncomingCall, SavedRecording
from .telnyx import TelnyxClient, TelnyxError

logger = logging.getLogger("uvicorn.error")


class CallRecorder:
    """Answers calls from one phone number and records them."""

    def __init__(self, telnyx: TelnyxClient, allowed_caller: str, recordings_dir: Path) -> None:
        self._telnyx = telnyx
        self._allowed_caller = allowed_caller
        self._recordings_dir = recordings_dir
        self._awaiting_answer: set[str] = set()

    async def handle(self, event: Event) -> None:
        try:
            match event.event_type:
                case "call.initiated":
                    await self._on_incoming(IncomingCall.model_validate(event.payload))
                case "call.answered":
                    await self._on_answered(Call.model_validate(event.payload))
                case "call.hangup":
                    self._on_hangup(Call.model_validate(event.payload))
                case "call.recording.saved":
                    await self._on_recording_saved(SavedRecording.model_validate(event.payload))
        except TelnyxError:
            logger.exception("Could not process %s", event.event_type)

    async def _on_incoming(self, call: IncomingCall) -> None:
        if call.direction != "incoming":
            return
        if call.caller != self._allowed_caller:
            logger.warning("Rejecting a call from an unknown number")
            await self._telnyx.reject(call.call_control_id)
            return
        logger.info("Answering call")
        self._awaiting_answer.add(call.call_control_id)
        await self._telnyx.answer(call.call_control_id)

    async def _on_answered(self, call: Call) -> None:
        # Telnyx can deliver an event twice; only the first one starts the recording.
        if call.call_control_id not in self._awaiting_answer:
            return
        self._awaiting_answer.remove(call.call_control_id)
        try:
            await self._telnyx.start_recording(call.call_control_id)
        except TelnyxError:
            # End the call so the caller notices that it is not being recorded.
            await self._telnyx.hang_up(call.call_control_id)
            raise
        logger.info("Recording started, the calls can be merged now")

    def _on_hangup(self, call: Call) -> None:
        self._awaiting_answer.discard(call.call_control_id)
        logger.info("Call ended")

    async def _on_recording_saved(self, recording: SavedRecording) -> None:
        started_at = recording.recording_started_at.astimezone()
        target = self._recordings_dir / f"{started_at:%Y-%m-%d_%H-%M-%S}_{recording.recording_id[:8]}.wav"
        if target.exists():
            return
        await self._telnyx.download_recording(recording.recording_id, recording.recording_urls.wav, target)
        logger.info("Saved %s", target)
