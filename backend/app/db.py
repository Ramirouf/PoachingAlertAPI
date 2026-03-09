import logging
from typing import Any

from bson import ObjectId
from pymongo import MongoClient
from pymongo.collection import Collection
from pymongo.database import Database

from app.config import settings

logger = logging.getLogger(__name__)

_mongo_client: MongoClient | None = None


def init_mongo() -> None:
    global _mongo_client

    if _mongo_client is not None:
        return

    logger.info("Initializing MongoDB client")
    try:
        _mongo_client = MongoClient(settings.mongodb_uri, serverSelectionTimeoutMS=3000)
        _mongo_client.admin.command("ping")
        get_detections_collection().create_index("msg_id", unique=True)
        logger.info("MongoDB connected")
    except Exception:
        _mongo_client = None
        logger.exception("MongoDB initialization failed")
        raise


def close_mongo() -> None:
    global _mongo_client

    if _mongo_client is None:
        return

    _mongo_client.close()
    _mongo_client = None
    logger.info("MongoDB connection closed")


def get_database() -> Database:
    if _mongo_client is None:
        raise RuntimeError("MongoDB client is not initialized")
    return _mongo_client[settings.mongo_db]


def get_detections_collection() -> Collection:
    return get_database()[settings.detections_collection]


def find_event_by_msg_id(msg_id: str) -> dict[str, Any] | None:
    return get_detections_collection().find_one({"msg_id": msg_id})


def insert_event(document: dict[str, Any]) -> ObjectId:
    result = get_detections_collection().insert_one(document)
    return result.inserted_id


def update_telegram_result(
    document_id: ObjectId | str,
    telegram_result: dict[str, Any],
    status: str,
) -> bool:
    object_id = ObjectId(document_id) if isinstance(document_id, str) else document_id
    result = get_detections_collection().update_one(
        {"_id": object_id},
        {"$set": {"telegram": telegram_result, "status": status}},
    )
    return result.matched_count == 1


def check_db_health() -> bool:
    if _mongo_client is None:
        return False
    try:
        _mongo_client.admin.command("ping")
        return True
    except Exception:
        return False
