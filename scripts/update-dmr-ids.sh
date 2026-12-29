#!/usr/bin/env bash
set -Eeuo pipefail

APP="${1:?Uso: update-dmr-ids.sh DIRECTORY_APP}"
DB_DIR="$APP/data/databases"
DB_FILE="$DB_DIR/DMRIds.dat"
URL="https://raw.githubusercontent.com/DMR-Database/database-beta/master/DMRIds.dat"

[[ -d "$DB_DIR" ]] || {
    echo "ERRORE: directory database inesistente: $DB_DIR" >&2
    exit 1
}

TMP=$(mktemp "$DB_DIR/.dmrids.XXXXXXXX")
trap 'rm -f -- "$TMP"' EXIT

echo "Aggiornamento database DMR: $DB_FILE"

curl --fail --location --silent --show-error \
    --retry 2 --connect-timeout 15 --max-time 180 \
    --output "$TMP" "$URL"

# Filtra e valida i record del database.
awk '
    NF == 0 { next }
    $1 ~ /^[0-9]+$/ && $1 > 0 && NF >= 2 {
        valid++
        print
        next
    }
    { invalid++ }
    END {
        printf "Record validi: %d - Scartati: %d\n", valid, invalid > "/dev/stderr"
        if (valid < 100000 || invalid > (valid + invalid) * 0.01)
            exit 1
    }
' "$TMP" > "$TMP.filtered" || {
    rm -f -- "$TMP.filtered"
    echo "ERRORE: database scaricato non valido." >&2
    exit 1
}

mv -f -- "$TMP.filtered" "$TMP"

# Mantiene proprietario e gruppo della directory database.
OWNER=$(stat -c '%u:%g' "$DB_DIR")
chown "$OWNER" "$TMP"
chmod 0640 "$TMP"

mv -f -- "$TMP" "$DB_FILE"

echo "Database DMR aggiornato correttamente."
wc -l "$DB_FILE"

# Aggiornamento database completo RadioID CSV.
CSV_DIR="$DB_DIR/completo"
CSV_FILE="$CSV_DIR/user.csv"

mkdir -p "$CSV_DIR"
chown "$OWNER" "$CSV_DIR"
chmod 0750 "$CSV_DIR"

CSV_TMP=$(mktemp "$CSV_DIR/.user.XXXXXXXX")
trap 'rm -f -- "$TMP" "$CSV_TMP"' EXIT

echo "Aggiornamento database completo RadioID"

curl --fail --location --silent --show-error \
    --retry 2 --connect-timeout 15 --max-time 180 \
    --output "$CSV_TMP" \
    https://radioid.net/static/user.csv

python3 - "$CSV_TMP" <<'PY'
import csv
import sys

with open(sys.argv[1], encoding="utf-8-sig", newline="") as f:
    reader = csv.DictReader(f)
    required = {
        "RADIO_ID", "CALLSIGN", "FIRST_NAME",
        "LAST_NAME", "CITY", "STATE", "COUNTRY"
    }

    if not required.issubset(reader.fieldnames or []):
        sys.exit("ERRORE: intestazione CSV non valida")

    valid = sum(
        1 for row in reader
        if (row.get("RADIO_ID") or "").isdigit()
        and (row.get("CALLSIGN") or "").strip()
    )

    print(f"Record CSV validi: {valid}")

    if valid < 100000:
        sys.exit("ERRORE: database CSV incompleto")
PY

if [[ -f "$CSV_FILE" ]]; then
    chown --reference="$CSV_FILE" "$CSV_TMP"
    chmod --reference="$CSV_FILE" "$CSV_TMP"
else
    chown "$OWNER" "$CSV_TMP"
    chmod 0640 "$CSV_TMP"
fi

mv -f -- "$CSV_TMP" "$CSV_FILE"

echo "Database completo RadioID aggiornato correttamente."
