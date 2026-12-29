#!/usr/bin/env python3
"""Salvataggio sicuro della configurazione della dashboard."""

import fcntl
import os
import shutil
import tempfile
from configparser import ConfigParser
from datetime import datetime
from pathlib import Path

from config import CONFIG_FILE

# DEPLOYMENT_ADMIN_V1
ALLOWED = {
    "deployment": {"mode", "mmdvm_ini", "node_id", "agent_topic_prefix"},
    "dashboard": {"language", "title", "min_heard_duration", "fm_net_label"},
    "repeater": {
        "callsign", "location", "city", "locator", "altitude",
        "tx_frequency", "rx_frequency", "shift", "power",
        "ctcss", "dmr_color_code"
    },
    "station": {
        "organization", "organization_description",
        "maintainers", "collaboration", "repeater_info"
    },
    "hardware": {"radio", "modem", "computer", "antenna"},
    "images": {"banner", "repeater", "logo"},
    "links": {'dstar_dashboard', 'dstar_dashboard_label', 'mmdvmhost_url', 'mmdvmhost_label', 'dmrgateway_url', 'dmrgateway_label', 'ysfgateway_url', 'ysfgateway_label', 'ircddbgateway_url', 'ircddbgateway_label', 'm17gateway_url', 'm17gateway_label', 'aprsgateway_url', 'aprsgateway_label'},
    "paths": {
        "mmdvm_dir", "mmdvm_file", "mmdvm_logs",
        "dmr_ids", "tg_list_dir", "tg_list_file"
    }
}


def save_config(changes):
    with CONFIG_FILE.with_name(".dashboard.lock").open("a+") as lock:
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
        return _save_config_locked(changes)


def _save_config_locked(changes):
    """Controlla e salva le impostazioni autorizzate."""
    if not isinstance(changes, dict) or not changes:
        raise ValueError("Configurazione non valida")

    cfg = ConfigParser(interpolation=None)
    with CONFIG_FILE.open("r", encoding="utf-8") as f:
        cfg.read_file(f)

    deployment = changes.get("deployment", {})
    if deployment and not isinstance(deployment, dict):
        raise ValueError("Configurazione deployment non valida")

    current_mode = cfg.get("deployment", "mode", fallback="local")
    target_mode = deployment.get("mode", current_mode)

    if target_mode not in ("local", "remote"):
        raise ValueError("Modalità deployment non valida")

    if target_mode == "remote":
        if "mmdvm_ini" in deployment:
            raise ValueError("MMDVM.ini non modificabile in modalità remota")
        if "paths" in changes and any(
            key in changes["paths"] for key in ("mmdvm_dir", "mmdvm_file")
        ):
            raise ValueError("Percorso MMDVM.ini bloccato in modalità remota")

        node = deployment.get(
            "node_id", cfg.get("deployment", "node_id", fallback="")
        )
        prefix = deployment.get(
            "agent_topic_prefix",
            cfg.get("deployment", "agent_topic_prefix", fallback="")
        )
        import re
        if not re.fullmatch(r"[A-Za-z0-9_.-]+", node):
            raise ValueError("Node ID Agent non valido")
        if not re.fullmatch(
            r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)*", prefix
        ):
            raise ValueError("Prefisso MQTT Agent non valido")

    for section, values in changes.items():
        if section not in ALLOWED or not isinstance(values, dict):
            raise ValueError("Sezione non autorizzata")

        if not cfg.has_section(section):
            raise ValueError("Sezione inesistente")

        for key, value in values.items():
            if key not in ALLOWED[section]:
                raise ValueError("Parametro non autorizzato")

            if not isinstance(value, str) or len(value) > 2048:
                raise ValueError("Valore non valido")

            if section == "station" and key == "repeater_info":
                value = value.replace("\r\n", "\n")
                if len(value) > 300 or len(value.split("\n")) > 2:
                    raise ValueError("Informazioni ripetitore: massimo 2 righe e 300 caratteri")
                if any((ord(c) < 32 and c != "\n") or ord(c) == 127 for c in value):
                    raise ValueError("Caratteri non consentiti")
            elif any(ord(c) < 32 or ord(c) == 127 for c in value):
                raise ValueError("Caratteri non consentiti")

            if section == "dashboard" and key == "min_heard_duration":
                try:
                    minimum = float(value)
                except (ValueError, TypeError):
                    raise ValueError("Durata minima non valida")

                if not 0 <= minimum < float("inf"):
                    raise ValueError("Durata minima non valida")

            if section == "dashboard" and key == "fm_net_label":
                if len(value) > 64:
                    raise ValueError("Dicitura FM NET: massimo 64 caratteri")

            cfg.set(section, key, value)

    # DEPLOYMENT_PATH_SYNC_V1
    if "deployment" in changes and "mmdvm_ini" in changes["deployment"]:
        from pathlib import PurePosixPath

        path = changes["deployment"]["mmdvm_ini"]
        if not path.startswith("/") or path.endswith("/"):
            raise ValueError("Percorso MMDVM.ini non valido")

        parsed = PurePosixPath(path)
        if parsed.name in ("", ".", ".."):
            raise ValueError("Nome file MMDVM.ini non valido")

        directory = str(parsed.parent)
        filename = parsed.name

        if "paths" in changes:
            for key, expected in (
                ("mmdvm_dir", directory),
                ("mmdvm_file", filename),
            ):
                if key in changes["paths"] and changes["paths"][key] != expected:
                    raise ValueError("Percorsi MMDVM.ini incoerenti")

        changes.setdefault("paths", {}).update({
            "mmdvm_dir": directory,
            "mmdvm_file": filename,
        })

        cfg.set("paths", "mmdvm_dir", directory)
        cfg.set("paths", "mmdvm_file", filename)

    if cfg.get("dashboard", "language", fallback="it") not in ("it", "en"):
        raise ValueError("Lingua non supportata")

    backup = CONFIG_FILE.with_name(
        CONFIG_FILE.name + ".bak-" +
        datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    )

    temporary = None

    try:
        shutil.copy2(CONFIG_FILE, backup)

        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=str(CONFIG_FILE.parent),
            prefix=".dashboard-",
            suffix=".tmp",
            delete=False
        ) as f:
            temporary = Path(f.name)
            original = CONFIG_FILE.read_text(encoding="utf-8")
            f.write(update_ini_text(original, changes))
            f.flush()
            os.fsync(f.fileno())

        original_stat = CONFIG_FILE.stat()
        os.chown(temporary, -1, original_stat.st_gid)
        os.chmod(temporary, 0o660)
        os.replace(str(temporary), str(CONFIG_FILE))

    finally:
        if temporary is not None and temporary.exists():
            temporary.unlink()

    return str(backup)


def update_ini_text(original, changes):
    """Update INI keys preserving other entries and multiline values."""
    import re
    section = None
    updated = set()
    result = []
    skipping_continuation = False
    for line in original.splitlines(keepends=True):
        if skipping_continuation:
            if line[:1].isspace() and line.strip() and not line.lstrip().startswith(("#", ";")):
                continue
            skipping_continuation = False
        header = re.match(r"^\[([^\]]+)\]$", line.strip())
        if header:
            section = header.group(1).strip()
        elif section in changes:
            match = re.match(r"^(\s*)([^=:#\s]+)([ \t]*=[ \t]*)([^\r\n]*)(\r?\n)?$", line)
            if match:
                key = match.group(2).lower()
                if key in changes[section]:
                    value = changes[section][key]
                    if section == "station" and key == "repeater_info":
                        value = value.replace("\r\n", "\n").replace("\n", "\n    ")
                        skipping_continuation = True
                    newline = match.group(5) or ""
                    line = match.group(1) + match.group(2) + match.group(3) + value + newline
                    updated.add((section, key))
        result.append(line)
    expected = {(sec, key) for sec, vals in changes.items() for key in vals}
    for key in ("min_heard_duration", "fm_net_label"):
        new_key = ("dashboard", key)
        if new_key in expected - updated:
            for i, line in enumerate(result):
                if line.strip() == "[dashboard]":
                    if not line.endswith("\n"):
                        result[i] += "\n"
                    result.insert(
                        i + 1,
                        key + " = " + changes["dashboard"][key] + "\n"
                    )
                    updated.add(new_key)
                    break

    if updated != expected:
        raise ValueError("Parametri non trovati nel file INI: " + str(sorted(expected - updated)))
    return "".join(result)
