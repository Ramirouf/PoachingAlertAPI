import logging
from datetime import datetime, timezone
from typing import Any

import requests

from app.config import settings
from app.schemas import EventPayload

logger = logging.getLogger(__name__)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def build_alert_text(event: EventPayload, db_id: str) -> str:
    lines = [
        "🚨 VALIDATED DETECTION",
        f"Nodes: {', '.join(str(node) for node in event.nodes)}",
    ]

    if event.event_ts:
        lines.append(f"Time (UTC): {event.event_ts}")
    if event.origin is not None:
        lines.append(f"Forwarder: {event.origin}")
    if event.lat is not None and event.lon is not None:
        lines.append(f"Location: {event.lat:.6f}, {event.lon:.6f}")
    if event.battery_v is not None:
        lines.append(f"Battery (forwarder): {event.battery_v:.2f} V")
    if db_id:
        lines.append(f"DB id: {db_id}")

    return "\n".join(lines)


def send_alert_to_all(event: EventPayload, db_id: str) -> dict[str, Any]:
    sent_at = _utc_now_iso()
    target_chat_ids = settings.telegram_chat_ids

    if not settings.telegram_bot_token:
        logger.warning("Telegram sending skipped: TELEGRAM_BOT_TOKEN is missing")
        return {
            "success": False,
            "skipped": True,
            "error": "TELEGRAM_BOT_TOKEN is not configured",
            "sent_at": sent_at,
            "target_chat_ids": target_chat_ids,
            "sent_count": 0,
            "failed_count": 0,
            "results": [],
        }

    if not target_chat_ids:
        logger.warning("Telegram sending skipped: no TELEGRAM_CHAT_IDS configured")
        return {
            "success": False,
            "skipped": True,
            "error": "TELEGRAM_CHAT_IDS is empty",
            "sent_at": sent_at,
            "target_chat_ids": target_chat_ids,
            "sent_count": 0,
            "failed_count": 0,
            "results": [],
        }

    url = f"https://api.telegram.org/bot{settings.telegram_bot_token}/sendMessage"
    text = build_alert_text(event, db_id)
    results: list[dict[str, Any]] = []
    sent_count = 0
    failed_count = 0

    for chat_id in target_chat_ids:
        try:
            response = requests.post(
                url,
                json={"chat_id": chat_id, "text": text},
                timeout=10,
            )
            response_data = response.json() if response.content else {}

            if response.ok and response_data.get("ok") is True:
                sent_count += 1
                logger.info("Telegram send success chat_id=%s", chat_id)
                results.append({"chat_id": chat_id, "ok": True})
            else:
                failed_count += 1
                error = str(response_data.get("description") or response.text)[:300]
                logger.error("Telegram send failed chat_id=%s error=%s", chat_id, error)
                results.append(
                    {
                        "chat_id": chat_id,
                        "ok": False,
                        "status_code": response.status_code,
                        "error": error,
                    }
                )
        except Exception as exc:
            failed_count += 1
            logger.exception("Telegram send exception chat_id=%s", chat_id)
            results.append({"chat_id": chat_id, "ok": False, "error": str(exc)})

    return {
        "success": failed_count == 0 and sent_count > 0,
        "skipped": False,
        "sent_at": sent_at,
        "target_chat_ids": target_chat_ids,
        "sent_count": sent_count,
        "failed_count": failed_count,
        "results": results,
    }
