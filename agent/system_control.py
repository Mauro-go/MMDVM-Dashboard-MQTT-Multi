"""Connessione MQTT dedicata al controllo amministrativo."""

import json
import logging
from pathlib import Path

import paho.mqtt.client as mqtt

from system_executor import SystemExecutor
from system_receiver import SystemControlReceiver
from system_worker import SystemControlWorker

LOG = logging.getLogger("system-control")


class SystemControl:
    def __init__(self, settings):
        broker = json.loads(
            Path(settings["system_broker_settings_file"]).read_text()
        )

        if not broker.get("username") or not broker.get("password"):
            raise ValueError("System control requires authentication")

        self.client = mqtt.Client(*([mqtt.CallbackAPIVersion.VERSION2] if hasattr(mqtt,"CallbackAPIVersion") else []),
            client_id="mmdvm-system-" + settings["node_id"],
            clean_session=True,
        )

        self.client.username_pw_set(
            broker["username"],
            broker["password"],
        )

        if broker.get("tls", False):
            self.client.tls_set(ca_certs=broker.get("ca_file"))

        self.client.reconnect_delay_set(1, 30)

        self.executor = SystemExecutor(
            reboot_enabled=settings.get("reboot_enabled") is True
        )

        self.worker = SystemControlWorker(self.executor)

        self.receiver = SystemControlReceiver(
            settings["node_id"],
            settings["topic_prefix"],
            Path("/var/lib/mmdvm-agent") / "system-control.sqlite3",
            worker=self.worker,
        )

        self.client.on_connect = self.on_connect
        self.client.on_disconnect = self.on_disconnect
        self.client.on_message = self.on_message

        self.broker = broker

    def on_connect(self, client, userdata, flags, rc, properties=None):
        if rc == 0:
            self.receiver.enabled = False
            client.subscribe(
                self.receiver.topics["command"], qos=1
            )
            LOG.info("System control broker connected")
        else:
            LOG.error("System control connection rejected: %s", rc)

    def on_subscribe(self, client, userdata, mid, granted_qos, properties=None):
        self.receiver.enabled = bool(
            granted_qos and all(q in (0, 1, 2) for q in granted_qos)
        )

    def on_disconnect(self, client, userdata, rc, *extra):
        self.receiver.enabled = False

    def on_message(self, client, userdata, message):
        try:
            self.receiver.on_message(client, message)
        except Exception:
            LOG.exception("System control request failed")

    def start(self):
        self.client.on_subscribe = self.on_subscribe

        self.worker.start(
            self.client.publish,
            self.receiver.topics["response"],
        )

        self.client.connect_async(
            self.broker["host"],
            int(self.broker.get("port", 1883)),
            keepalive=30,
        )

        self.client.loop_start()

    def stop(self):
        self.receiver.enabled = False
        self.worker.stop()
        self.client.disconnect()
        self.client.loop_stop()
