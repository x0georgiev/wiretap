import base64
import time

from nacl.exceptions import BadSignatureError
from nacl.signing import VerifyKey

MAX_AGE_SECONDS = 300


def is_valid_signature(body: bytes, signature: str, timestamp: str, public_key: bytes) -> bool:
    """Check that Telnyx signed this webhook recently.

    Telnyx signs "{timestamp}|{body}" with Ed25519 and sends the signature as base64.
    """
    try:
        if abs(time.time() - int(timestamp)) > MAX_AGE_SECONDS:
            return False
        VerifyKey(public_key).verify(f"{timestamp}|".encode() + body, base64.b64decode(signature))
    except (ValueError, BadSignatureError):
        return False
    return True
