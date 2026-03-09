import logging
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import FastAPI

from app.db import close_mongo, init_mongo
from app.mqtt_client import MQTTWorker
from app.processor import process_event
from app.routers import health_router
from app.schemas import TestAlertRequest

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger(__name__)


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _build_test_payload(request: TestAlertRequest) -> dict[str, object]:
    msg_id = request.msg_id or str(uuid4())
    event_ts = request.event_ts or _utc_now_iso()
    origin = request.origin if request.origin is not None else request.nodes[-1]
    lat = request.lat if request.lat is not None else -26.123456
    lon = request.lon if request.lon is not None else -54.123456
    battery_v = request.battery_v if request.battery_v is not None else 3.85

    raw = request.raw
    if raw is None:
        raw = (
            f"AVM;NODES={','.join(str(node) for node in request.nodes)};"
            f"TS={event_ts};ORIG={origin};LAT={lat};LON={lon};BAT={battery_v}"
        )

    return {
        "msg_id": msg_id,
        "type": "AVM",
        "nodes": request.nodes,
        "event_ts": event_ts,
        "origin": origin,
        "lat": lat,
        "lon": lon,
        "battery_v": battery_v,
        "raw": raw,
    }


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("API startup")
    init_mongo()

    mqtt_worker = MQTTWorker()
    mqtt_worker.start()
    app.state.mqtt_worker = mqtt_worker

    try:
        yield
    finally:
        logger.info("API shutdown")
        worker = getattr(app.state, "mqtt_worker", None)
        if worker is not None:
            worker.stop()
        close_mongo()


app = FastAPI(title="Poaching Alert API", lifespan=lifespan)
app.include_router(health_router)


@app.post("/test-alert")
def test_alert(request: TestAlertRequest | None = None) -> dict[str, object]:
    request_data = request or TestAlertRequest()
    payload = _build_test_payload(request_data)
    result = process_event(payload, source="test-alert")
    return {"payload": payload, "result": result}
