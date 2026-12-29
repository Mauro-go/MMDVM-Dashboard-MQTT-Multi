import configparser
import datetime
import json
import threading
import time
from pathlib import Path

import paho.mqtt.client as mqtt


class NXDNMonitor:
    def __init__(self, config_path):
        self.config_path = Path(config_path)
        self.client = None
        self.lock = threading.Lock()
        self.connected = False
        self.event = {}
        self.status = None
        self.status_time = 0
        self.last_poll = float('-inf')

    def start(self):
        if self.client is not None:
            return

        if not self.config_path.is_file():
            return

        cfg = configparser.ConfigParser(
            interpolation=None, strict=False
        )
        cfg.read(self.config_path, encoding='utf-8')

        if not cfg.has_section('MQTT'):
            return

        self.prefix = cfg.get('MQTT', 'Name').rstrip('/')
        self.remote = cfg.getboolean(
            'Remote Commands', 'Enable', fallback=False
        )

        client = mqtt.Client(
            *([mqtt.CallbackAPIVersion.VERSION2] if hasattr(mqtt, "CallbackAPIVersion") else []),
            client_id=''
        )

        if cfg.getboolean('MQTT', 'Auth', fallback=False):
            client.username_pw_set(
                cfg.get('MQTT', 'Username'),
                cfg.get('MQTT', 'Password')
            )

        client.on_connect = self.on_connect
        client.on_disconnect = self.on_disconnect
        client.on_message = self.on_message
        client.reconnect_delay_set(1, 30)

        client.connect_async(
            cfg.get('MQTT', 'Address'),
            cfg.getint('MQTT', 'Port', fallback=1883),
            keepalive=60
        )

        self.client = client
        client.loop_start()

    def on_connect(self, client, userdata, flags,
                   reason_code=None, properties=None):
        if reason_code != 0:
            return

        client.subscribe(self.prefix + '/json')
        client.subscribe(self.prefix + '/response')

        with self.lock:
            self.connected = True
            self.last_poll = float('-inf')

    def on_disconnect(self, client, userdata, flags,
                      reason_code, properties=None):
        with self.lock:
            self.connected = False
            self.status = None
            self.event = {}

    def on_message(self, client, userdata, msg):
        payload = msg.payload.decode(errors='replace')

        with self.lock:
            if msg.topic == self.prefix + '/json':
                try:
                    event = json.loads(payload).get('link')
                    if isinstance(event, dict):
                        self.event = event
                except (ValueError, AttributeError):
                    pass

            elif msg.topic == self.prefix + '/response':
                if payload.strip() in ('nxdn:conn', 'nxdn:disc'):
                    self.status = payload.strip()
                    self.status_time = time.monotonic()

    def collect(self):
        self.start()

        with self.lock:
            if not self.connected:
                return {}

            now = time.monotonic()

            if self.remote and now - self.last_poll >= 30:
                self.client.publish(
                    self.prefix + '/command', 'status'
                )
                self.last_poll = now

            event = dict(self.event)
            status = self.status
            status_fresh = now - self.status_time <= 60

        action = event.get('action')
        reason = event.get('reason')
        tg = event.get('talkgroup')

        stamp = event.get('timestamp') or (
            datetime.datetime.now(
                datetime.timezone.utc
            ).isoformat()
        )

        try:
            age = time.time() - datetime.datetime.fromisoformat(
                stamp.replace('Z', '+00:00')
            ).timestamp()
            fresh = -10 <= age <= 300
        except (ValueError, TypeError):
            fresh = False

        verified = False

        if status_fresh and status == 'nxdn:disc':
            target = 'NXDN'
            state = 'disconnected'
            fresh = True

        elif action == 'unlinked':
            target = 'NXDN'
            state = 'disconnected'

        elif action == 'failed':
            target = 'TG ' + str(tg)
            state = 'failed'

        elif tg is not None:
            target = 'TG ' + str(tg)

            if action == 'linking' and reason in (
                'established', 'network'
            ):
                state = 'connected'
                verified = (
                    fresh and status_fresh
                    and status == 'nxdn:conn'
                )
            else:
                state = 'linking'

        else:
            return {}

        return {
            target: {
                'state': state,
                'verified': verified,
                'fresh': fresh,
                'timestamp': stamp,
                'message': 'NXDN: ' + str(action)
                           + ' / ' + str(reason)
                           + ' / ' + str(status)
            }
        }

    def stop(self):
        if self.client is not None:
            self.client.disconnect()
            self.client.loop_stop()
            self.client = None
