import csv
from pathlib import Path
from threading import Lock

FILE = Path(__file__).resolve().parent.parent / "data/databases/NXDN.csv"

_IDS = {}
_SIGNATURE = None
_LOCK = Lock()


def get_nxdn_ids():
    global _IDS, _SIGNATURE

    with _LOCK:
        try:
            st = FILE.stat()
            signature = (st.st_mtime_ns, st.st_size)

            if signature == _SIGNATURE:
                return _IDS

            result = {}

            with FILE.open(encoding="utf-8-sig", newline="") as f:
                reader = csv.DictReader(f)

                for row in reader:
                    radio_id = (row.get("RADIO_ID") or "").strip()
                    callsign = (row.get("CALLSIGN") or "").strip()

                    if radio_id.isdigit() and callsign:
                        result[radio_id] = {
                            "callsign": callsign,
                            "name": (row.get("FIRST_NAME") or "").strip()
                        }

            if result:
                _IDS = result
                _SIGNATURE = signature

        except (OSError, csv.Error, UnicodeError):
            pass

        return _IDS
