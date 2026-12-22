from pathlib import Path
from typing import Annotated

from pydantic import Base64Bytes, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

PhoneNumber = Annotated[str, Field(pattern=r"^\+[1-9]\d{7,14}$")]
PublicKey = Annotated[Base64Bytes, Field(min_length=32, max_length=32)]


class Settings(BaseSettings):
    """Settings read from environment variables or the .env file."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    telnyx_api_key: Annotated[SecretStr, Field(min_length=1)]
    telnyx_public_key: PublicKey
    allowed_caller: PhoneNumber
    port: int = 8010
    recordings_dir: Path = Path("recordings")
