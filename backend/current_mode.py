"""Current operating mode from native MMDVMHost MQTT events."""

import json
import time
from node_paths import data_file

STATE = data_file("current-mode.json")

VALID = {
    "idle", "dmr", "dstar", "ysf", "fm",
    "p25", "nxdn", "m17", "pocsag", "ax25",
    "lockout", "error"
}


def save(mode, timestamp=None, topic=None):
    STATE.parent.mkdir(parents=True, exist_ok=True)

    data = {
        "mode": mode,
        "timestamp": timestamp,
        "topic": topic,
        "received_at": time.time()
    }

    temp = STATE.with_name(STATE.name + ".tmp")
    temp.write_text(json.dumps(data), encoding="utf-8")
    temp.replace(STATE)


def invalidate():
    save("unknown")


def ingest(topic, event, expected_base):
    if not expected_base or topic != expected_base + "/json":
        return False

    payload = event.get("MMDVM")

    if not isinstance(payload, dict):
        return False

    mode = payload.get("mode")

    if not isinstance(mode, str):
        return False

    mode = mode.lower().replace("-", "").replace(".", "")

    if mode not in VALID:
        return False

    save(mode, payload.get("timestamp"), topic)
    return True


def snapshot(expected_base):
    try:
        data = json.loads(STATE.read_text(encoding="utf-8"))

        if (
            expected_base
            and data.get("topic") == expected_base + "/json"
            and data.get("mode") in VALID
        ):
            return {
                "available": True,
                "mode": data["mode"],
                "timestamp": data.get("timestamp")
            }

    except (OSError, ValueError, TypeError):
        pass

    return {
        "available": False,
        "mode": "unknown",
        "timestamp": None
    }
