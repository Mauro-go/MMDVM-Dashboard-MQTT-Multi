import configparser
import socket
import datetime
from pathlib import Path


def collect_m17(config_path):
    cfg = configparser.ConfigParser(
        interpolation=None, strict=False
    )

    if not Path(config_path).is_file():
        return {}

    cfg.read(config_path, encoding='utf-8')

    if not cfg.getboolean('Remote Commands', 'Enable', fallback=False):
        return {}

    port = cfg.getint('Remote Commands', 'Port', fallback=6076)

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.settimeout(1.0)
            sock.connect(('127.0.0.1', port))

            sock.send(b'status')
            status = sock.recv(1024).decode().strip()

            sock.send(b'host')
            host = sock.recv(1024).decode().strip()

        if status not in ('m17:conn', 'm17:disc'):
            return {}

        target = host.split(':', 1)[-1].strip('"')
        connected = status == 'm17:conn'

        if connected and target in ('NONE', ''):
            return {}

        if not connected:
            target = 'M17'

        return {
            target: {
                'state': 'connected' if connected else 'disconnected',
                'verified': connected,
                'fresh': True,
                'timestamp': datetime.datetime.now(
                    datetime.timezone.utc
                ).isoformat(),
                'message': 'M17 Gateway UDP status: ' + status,
            }
        }

    except OSError:
        return {}
