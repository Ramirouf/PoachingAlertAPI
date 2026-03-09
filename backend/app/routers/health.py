from fastapi import APIRouter, Request

from app.db import check_db_health

router = APIRouter()


@router.get("/health")
def health(request: Request) -> dict[str, object]:
    mongo_reachable = check_db_health()
    mqtt_worker = getattr(request.app.state, "mqtt_worker", None)
    mqtt_worker_initialized = mqtt_worker is not None and mqtt_worker.is_running

    status = "ok" if mongo_reachable and mqtt_worker_initialized else "degraded"

    return {
        "status": status,
        "api": "alive",
        "mongo_reachable": mongo_reachable,
        "mqtt_worker_initialized": mqtt_worker_initialized,
    }
