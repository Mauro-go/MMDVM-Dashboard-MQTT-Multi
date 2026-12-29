#!/bin/bash
set -euo pipefail

DIR="$1/data/databases"
TMP=$(mktemp "$DIR/.NXDN.XXXXXX")
trap 'rm -f "$TMP"' EXIT

curl -fsSL --retry 2 --connect-timeout 10 --max-time 60 \
https://radioid.net/static/nxdn.csv \
-o "$TMP"

python3 - "$TMP" <<'PY'
import csv
import sys

with open(sys.argv[1], encoding="utf-8-sig") as f:
    rows = list(csv.DictReader(f))

assert len(rows) >= 10000, "Database NXDN incompleto"
assert "RADIO_ID" in rows[0] and "CALLSIGN" in rows[0]

print("Identificativi NXDN:", len(rows))
PY

chown --reference="$DIR" "$TMP"
chmod 0640 "$TMP"

mv "$TMP" "$DIR/NXDN.csv"

echo "Database NXDN aggiornato"
