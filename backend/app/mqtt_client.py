import json
import logging
from typing import Any

import paho.mqtt.client as mqtt

from app.config import settings
from app.processor import process_event

logger = logging.getLogger(__name__)


class MQTTWorker:
    def __init__(self) -> None:
        self._running = False
        self._connected = False
        self.client = self._create_client()

    def _create_client(self) -> mqtt.Client:
        try:
            client = mqtt.Client(
                callback_api_version=mqtt.CallbackAPIVersion.VERSION1,
                client_id="poaching-alert-api",
            )
        except (AttributeError, TypeError):
            client = mqtt.Client(client_id="poaching-alert-api")

        if settings.mqtt_username:
            client.username_pw_set(settings.mqtt_username, settings.mqtt_password)

        client.on_connect = self._on_connect
        client.on_disconnect = self._on_disconnect
        client.on_message = self._on_message
        client.reconnect_delay_set(min_delay=1, max_delay=30)
        return client

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def is_connected(self) -> bool:
        return self._connected

    def start(self) -> None:
        if self._running:
            return

        logger.info(
            "Starting MQTT worker host=%s port=%s topic=%s",
            settings.mqtt_host,
            settings.mqtt_port,
            settings.mqtt_topic,
        )
        self.client.connect_async(settings.mqtt_host, settings.mqtt_port, keepalive=60)
        self.client.loop_start()
        self._running = True

    def stop(self) -> None:
        if not self._running:
            return

        logger.info("Stopping MQTT worker")
        self.client.disconnect()
        self.client.loop_stop()
        self._running = False
        self._connected = False

    def _on_connect(
        self,
        client: mqtt.Client,
        _userdata: Any,
        _flags: Any,
        reason_code: Any,
        _properties: Any = None,
    ) -> None:
        rc = int(reason_code)
        if rc == 0:
            self._connected = True
            logger.info("MQTT connected")
            client.subscribe(settings.mqtt_topic, qos=1)
            logger.info("MQTT subscribed topic=%s", settings.mqtt_topic)
        else:
            self._connected = False
            logger.error("MQTT connect failed rc=%s", rc)

    def _on_disconnect(
        self,
        _client: mqtt.Client,
        _userdata: Any,
        reason_code: Any,
        _properties: Any = None,
    ) -> None:
        self._connected = False
        logger.warning("MQTT disconnected rc=%s", reason_code)

    def _on_message(self, _client: mqtt.Client, _userdata: Any, message: mqtt.MQTTMessage) -> None:
        try:
            payload_text = message.payload.decode("utf-8")
            payload = json.loads(payload_text)
        except Exception as exc:
            logger.warning("Invalid MQTT payload topic=%s error=%s", message.topic, exc)
            return

        result = process_event(payload, source="mqtt")
        logger.info(
            "MQTT message processed topic=%s msg_id=%s status=%s",
            message.topic,
            payload.get("msg_id"),
            result.get("status"),
        )
