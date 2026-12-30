# PoachingAlertAPI

Receiver-side backend for an anti-poaching gunshot detection system. It subscribes to validated LoRa detections over MQTT, deduplicates and stores them in MongoDB, and alerts responders on Telegram.

Presented as the poster **"Receiver-side pipeline for validated LoRa gunshot detections"** (R. Uffelmann, S. E. Moya) at CAE 2026 and IEEE ARGENCON 2026.

## How it works

```mermaid
flowchart LR
    LoRa["LoRa detection network<br/>(not in this repo)"] -->|"JSON on poaching/validated"| MQTT(["Mosquitto broker"])
    MQTT -->|"subscribe, QoS 1"| API["FastAPI backend"]
    API -->|"store"| DB[("MongoDB")]
    API -->|"alert"| TG["Telegram Bot API"]
    TG --> R["Responders' chats"]
```

Each message goes through four steps (`backend/app/processor.py`):

1. **Validate** with Pydantic: `msg_id` is required, `type` must be `AVM`, and at least two nodes must have reported the event.
2. **Deduplicate** by `msg_id`, with a lookup plus a unique index in MongoDB. QoS 1 can deliver a message more than once, so this keeps responders from getting repeated alerts.
3. **Store** the event with its reception time and source (`mqtt` or `test-alert`).
4. **Alert** every configured Telegram chat. The per-chat result is saved on the event, with a status of `alert_sent`, `alert_partial`, `alert_failed` or `alert_skipped`.

The MQTT client reconnects automatically (1 to 30 s backoff). If Telegram is not configured, events are still stored and marked `alert_skipped`.

## Message format

Published to `poaching/validated` (configurable):

```json
{
  "msg_id": "demo-1",
  "type": "AVM",
  "nodes": [1, 3],
  "event_ts": "2026-03-10T14:22:05Z",
  "origin": 3,
  "lat": -26.123456,
  "lon": -54.123456,
  "battery_v": 3.85,
  "raw": "AVM;NODES=1,3;TS=2026-03-10T14:22:05Z;ORIG=3;LAT=-26.123456;LON=-54.123456;BAT=3.85"
}
```

| Field | Required | Description |
|---|---|---|
| `msg_id` | yes | Unique message ID, used for deduplication |
| `type` | yes | Must be `AVM` |
| `nodes` | yes | IDs of the nodes that detected the event (at least 2) |
| `event_ts` | no | Detection time, ISO 8601 UTC |
| `origin` | no | ID of the forwarding node |
| `lat`, `lon` | no | Event location |
| `battery_v` | no | Forwarder battery voltage |
| `raw` | no | Original message. If missing, the JSON payload is stored instead |

Resulting Telegram alert:

```
🚨 VALIDATED DETECTION
Nodes: 1, 3
Time (UTC): 2026-03-10T14:22:05Z
Forwarder: 3
Location: -26.123456, -54.123456
Battery (forwarder): 3.85 V
DB id: <MongoDB document id>
```

## API

| Method | Path | Description |
|---|---|---|
| `GET` | `/health` | `ok` if MongoDB is reachable and the MQTT worker is running, otherwise `degraded` |
| `POST` | `/test-alert` | Runs a synthetic detection through the full pipeline. The body is optional and accepts any message field. It is stored and alerted like a real event |

Interactive docs at `http://localhost:8000/docs`.

## Run it

Requires Docker with Docker Compose.

1. Create the environment file and fill it in:

   ```bash
   cp .env.example .env
   ```

2. Create the Mosquitto password file. The broker rejects anonymous clients, and the credentials must match `MQTT_USERNAME` and `MQTT_PASSWORD`:

   ```bash
   docker run --rm -v "$PWD/mosquitto/config:/mosquitto/config" eclipse-mosquitto:2.1.2-alpine \
     mosquitto_passwd -c -b /mosquitto/config/passwd <MQTT_USERNAME> <MQTT_PASSWORD>
   ```

3. Start the stack:

   ```bash
   docker compose up -d --build
   curl http://localhost:8000/health
   ```

4. Send a test detection, through the API or as a real MQTT message:

   ```bash
   curl -X POST http://localhost:8000/test-alert

   docker exec mosquitto mosquitto_pub -u <MQTT_USERNAME> -P <MQTT_PASSWORD> \
     -t poaching/validated -q 1 -m '{"msg_id":"demo-1","type":"AVM","nodes":[1,3]}'
   ```

## Configuration

Set in `.env`. Docker Compose sets `MQTT_HOST`, `MQTT_PORT` and `MONGODB_URI` from these.

| Variable | Description |
|---|---|
| `MQTT_USERNAME`, `MQTT_PASSWORD` | Broker credentials |
| `MQTT_TOPIC` | Topic to subscribe to (default `poaching/validated`) |
| `MONGO_ROOT_USERNAME`, `MONGO_ROOT_PASSWORD` | MongoDB root user, created on first start |
| `MONGO_DB` | Database name |
| `TELEGRAM_BOT_TOKEN` | Bot token from @BotFather |
| `TELEGRAM_CHAT_IDS` | Comma-separated chat IDs that receive alerts |

## Project structure

```
backend/
  app/
    main.py              FastAPI app, startup/shutdown, /test-alert
    mqtt_client.py       MQTT subscriber (paho-mqtt)
    processor.py         validate, deduplicate, store, alert
    schemas.py           Pydantic message models
    db.py                MongoDB access, unique index on msg_id
    telegram_service.py  Telegram Bot API alerts
    config.py            settings from environment variables
    routers/health.py    /health
  Dockerfile
  requirements.txt
mosquitto/config/mosquitto.conf
docker-compose.yml
```

## Known limitations

- MQTT runs on port 1883 without TLS. Enable TLS before running it outside a trusted network.
- `/test-alert` has no authentication, so anyone who can reach port 8000 can trigger alerts.
- No automated tests yet.

## Credits

Part of an anti-poaching project at Facultad de Ingeniería, Universidad Nacional de Misiones (Argentina). This repository is the receiver-side backend. The LoRa detection network and its communication layer are Sergio E. Moya's work.

## License

MIT
