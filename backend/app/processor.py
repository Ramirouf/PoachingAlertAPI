import json
import logging
from datetime import datetime, timezone
from typing import Any

from pydantic import ValidationError
from pymongo.errors import DuplicateKeyError, PyMongoError

from app.db import find_event_by_msg_id, insert_event, update_telegram_result
from app.schemas import EventPayload
from app.telegram_service import send_alert_to_all

logger = logging.getLogger(__name__)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _build_document(event: EventPayload, source: str, payload: dict[str, Any]) -> dict[str, Any]:
    raw_value = event.raw
    if raw_value is None:
        raw_value = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)

    return {
        "msg_id": event.msg_id,
        "type": event.type,
        "nodes": event.nodes,
        "event_ts": event.event_ts,
        "received_ts": _utc_now_iso(),
        "origin": event.origin,
        "lat": event.lat,
        "lon": event.lon,
        "battery_v": event.battery_v,
        "raw": raw_value,
        "telegram": {},
        "status": "stored",
        "source": source,
    }


def _resolve_telegram_status(telegram_result: dict[str, Any]) -> str:
    if telegram_result.get("skipped"):
        return "alert_skipped"

    sent_count = int(telegram_result.get("sent_count", 0))
    failed_count = int(telegram_result.get("failed_count", 0))

    if sent_count > 0 and failed_count == 0:
        return "alert_sent"
    if sent_count > 0 and failed_count > 0:
        return "alert_partial"
    if failed_count > 0:
        return "alert_failed"
    return "alert_skipped"


def process_event(payload: dict[str, Any], source: str = "mqtt") -> dict[str, Any]:
    try:
        event = EventPayload.model_validate(payload)
    except ValidationError as exc:
        logger.warning("Payload validation failure: %s", exc.errors())
        return {
            "status": "invalid_payload",
            "detail": "validation_failed",
        }

    try:
        existing = find_event_by_msg_id(event.msg_id)
    except PyMongoError:
        logger.exception("DB duplicate lookup failed msg_id=%s", event.msg_id)
        return {
            "status": "db_lookup_failed",
            "msg_id": event.msg_id,
        }

    if existing:
        logger.info("Duplicate suppressed msg_id=%s", event.msg_id)
        return {
            "status": "duplicate",
            "msg_id": event.msg_id,
            "document_id": str(existing.get("_id")),
        }

    document = _build_document(event, source, payload)

    try:
        inserted_id = insert_event(document)
        logger.info("DB insert success msg_id=%s document_id=%s", event.msg_id, inserted_id)
    except DuplicateKeyError:
        logger.info("Duplicate suppressed at insert msg_id=%s", event.msg_id)
        return {
            "status": "duplicate",
            "msg_id": event.msg_id,
        }
    except PyMongoError:
        logger.exception("DB insert failed msg_id=%s", event.msg_id)
        return {
            "status": "db_insert_failed",
            "msg_id": event.msg_id,
        }

    telegram_result = send_alert_to_all(event, str(inserted_id))
    telegram_status = _resolve_telegram_status(telegram_result)

    try:
        updated = update_telegram_result(inserted_id, telegram_result, telegram_status)
        if not updated:
            logger.error(
                "Failed to update Telegram result msg_id=%s document_id=%s",
                event.msg_id,
                inserted_id,
            )
    except PyMongoError:
        logger.exception("DB update failed for Telegram result msg_id=%s", event.msg_id)

    if telegram_status in {"alert_sent", "alert_partial"}:
        logger.info("Telegram send success msg_id=%s status=%s", event.msg_id, telegram_status)
    elif telegram_status == "alert_failed":
        logger.error("Telegram send failed msg_id=%s", event.msg_id)
    else:
        logger.warning("Telegram send skipped msg_id=%s", event.msg_id)

    return {
        "status": "processed",
        "msg_id": event.msg_id,
        "document_id": str(inserted_id),
        "telegram_status": telegram_status,
    }
