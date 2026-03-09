import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


def _read_env(name: str, default: str | None = None) -> str:
    value = os.getenv(name, default)
    if value is None or value == "":
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


def _read_env_int(name: str, default: int) -> int:
    value = os.getenv(name)
    if value is None or value == "":
        return default
    try:
        return int(value)
    except ValueError as exc:
        raise RuntimeError(f"Invalid integer value for {name}: {value}") from exc


def _parse_chat_ids(raw_value: str | None) -> list[str]:
    if not raw_value:
        return []
    return [item.strip() for item in raw_value.split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    mqtt_host: str
    mqtt_port: int
    mqtt_username: str | None
    mqtt_password: str | None
    mqtt_topic: str
    mongodb_uri: str
    mongo_db: str
    telegram_bot_token: str | None
    telegram_chat_ids: list[str]
    detections_collection: str = "detections"


def load_settings() -> Settings:
    return Settings(
        mqtt_host=_read_env("MQTT_HOST", "mosquitto"),
        mqtt_port=_read_env_int("MQTT_PORT", 1883),
        mqtt_username=os.getenv("MQTT_USERNAME") or None,
        mqtt_password=os.getenv("MQTT_PASSWORD") or None,
        mqtt_topic=_read_env("MQTT_TOPIC", "poaching/validated"),
        mongodb_uri=_read_env("MONGODB_URI"),
        mongo_db=_read_env("MONGO_DB"),
        telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN") or None,
        telegram_chat_ids=_parse_chat_ids(os.getenv("TELEGRAM_CHAT_IDS")),
    )


settings = load_settings()
