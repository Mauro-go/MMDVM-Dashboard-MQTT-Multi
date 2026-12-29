from node_paths import data_file
from dstar_reflector import resolve_dstar_reflector_at
from contextlib import closing
#!/usr/bin/env python3
"""Read-only reconstruction of MQTT transmissions from events.sqlite3.

Prototype: DMR and D-Star completed calls; FM RF intervals are provisional.
Does not modify the existing collector, database schema or Flask service.
"""
import json
import sqlite3
from datetime import datetime, timezone, timedelta
from pathlib import Path

DB = data_file('events.sqlite3')


def dt(value):
    try:
        return datetime.fromisoformat(value.replace('Z', '+00:00'))
    except (ValueError, AttributeError):
        return None


def local_date_time(value):
    t = dt(value)
    if t is None:
        return '', ''
    local = t.astimezone()
    return local.strftime('%Y-%m-%d'), local.strftime('%H:%M:%S')


def read_events(db=DB, since=None):
    # Open read-only: safe to run while the collector writes.
    uri = Path(db).resolve().as_uri() + '?mode=ro'
    with closing(sqlite3.connect(uri, uri=True, timeout=5)) as con:
        sql = 'SELECT id,timestamp,mode,action,payload FROM events'
        if since is None:
            rows = con.execute(sql + ' ORDER BY id').fetchall()
        else:
            rows = con.execute(
                sql + ' WHERE timestamp >= ? ORDER BY id',
                (since,)
            ).fetchall()
    for event_id, timestamp, mode, action, raw in rows:
        try:
            payload = json.loads(raw)
        except (TypeError, ValueError):
            continue
        if isinstance(payload, dict):
            yield event_id, timestamp, mode, action, payload



def match_fm_identities(events):
    fm_starts = []
    identities = {}
    fm_active = False

    for eid, timestamp, mode, action, p in events:
        t = dt(timestamp)
        if t is None or t.tzinfo is None:
            continue

        if mode == 'FM':
            state = p.get('state', action)

            if state in ('relaying_rf', 'relaying_ext'):
                if not fm_active and state == 'relaying_ext':
                    fm_starts.append((eid, t))
                fm_active = True

            elif state in (
                'relaying_wait_rf', 'relaying_wait_ext',
                'hang', 'listening',
                'timeout_rf', 'timeout_wait_rf',
                'timeout_ext', 'timeout_wait_ext'
            ):
                fm_active = False

        elif (
            mode == 'SVXLink'
            and p.get('mode') == 'FM'
            and p.get('source') == 'echolink'
        ):
            stream = p.get('stream_id')
            call = str(p.get('src_callsign') or '').strip().upper()

            if not stream:
                continue

            if action == 'start' and call:
                identities[stream] = [t, call, None]

            elif action == 'end' and stream in identities:
                identities[stream][2] = t

    candidates = {}
    usage = {}

    for eid, started in fm_starts:
        matches = []

        for stream, (t, call, ended) in identities.items():
            if abs((started - t).total_seconds()) > 2:
                continue
            if ended is not None and ended < started:
                continue

            matches.append((stream, call))
            usage[stream] = usage.get(stream, 0) + 1

        candidates[eid] = matches

    return {
        eid: matches[0][1]
        for eid, matches in candidates.items()
        if len(matches) == 1 and usage[matches[0][0]] == 1
    }


def nxdn_destination(payload):
    dst = payload.get("dst_id")
    if dst is None or dst == "":
        return str(payload.get("dst_callsign") or payload.get("reflector") or "")

    group = str(payload.get("group") or "").lower()
    prefix = "TG " if group in ("yes", "true", "1") else ""
    return prefix + str(dst)


def reconstruct(db=DB):
    active = {}
    completed = []
    fm = None
    fm_direction = 'RF'
    fm_rssi = []
    fm_callsign = ''
    events = list(read_events(db))
    identities = match_fm_identities(events)
    for event_id, timestamp, mode, action, p in events:
        if mode in ('DMR', 'D-Star', 'YSF', 'P25', 'NXDN', 'M17'):
            slot = p.get('slot') if mode == 'DMR' else None
            key = (mode, slot)
            if action == 'start' or (mode == 'YSF' and action == 'late_entry'):
                active[key] = (timestamp, p)
            elif action in ('end', 'lost'):
                start = active.pop(key, None)
                if start is None:
                    continue
                started, head = start
                direction = 'RF' if head.get('source') == 'rf' else 'NET' if head.get('source') == 'network' else '?'
                source = str(head.get('src_id') or head.get('src_callsign') or head.get('src_info') or '').strip()
                callsign = str(head.get('src_info') or '').strip() if mode == 'DMR' else str(head.get('src_callsign') or '').strip()
                if mode == 'D-Star' and head.get('src_ext'):
                    callsign += ' /' + str(head['src_ext']).strip().lstrip('/')
                destination_tg = None
                if mode == 'DMR':
                    destination = ('TG ' if head.get('group') == 'yes' else '') + str(head.get('dst_id', ''))
                    if head.get('group') == 'yes':
                        from parser import load_tg_labels
                        tg = str(head.get('dst_id', '')).strip()
                        ts = str(slot) if slot is not None else ''
                        label = load_tg_labels().get((ts, tg))
                        if label:
                            destination = label
                            destination_tg = tg
                elif mode == 'NXDN':
                    destination = nxdn_destination(head)
                else:
                    destination = str(head.get('dst_callsign') or head.get('reflector') or '').strip()
                    if mode == 'YSF':
                        dg = head.get('dg-id')
                        reflector = str(head.get('reflector') or '').strip()
                        destination = ('DG-ID ' + str(dg) if dg is not None else '')
                        if reflector:
                            destination += (' @ ' if destination else '') + reflector
                reflector = str(head.get('reflector') or '').strip()
                if mode == 'D-Star':
                    reflector = resolve_dstar_reflector_at(
                        source=head.get('source'),
                        timestamp=started,
                        reflector=reflector,
                        db=db,
                    )
                rssi = p.get('rssi')
                rssi_avg = rssi.get('ave') if isinstance(rssi, dict) else None
                date, time = local_date_time(started)
                completed.append({
                    'date': date, 'time': time, 'mode': mode,
                    'direction': direction, 'source': source, 'callsign': callsign,
                    'name': '', 'destination': destination, 'slot': slot,
                    'destination_tg': destination_tg,
                    'reflector': reflector,
                    'duration': p.get('duration'), 'ber': p.get('ber'),
                    'rssi': rssi_avg, 'loss': p.get('loss'),
                    'type': mode.lower().replace('-', '') + ('_rf' if direction == 'RF' else '_net'),
                    'end_action': action, 'ysf_mode': head.get('mode') if mode == 'YSF' else None, '_timestamp': started,
                })
        elif mode == 'RSSI':
            if fm is not None and fm_direction == 'RF' and p.get('mode') == 'FM':
                value = p.get('value')
                if type(value) in (int, float) and -200 <= value < 0:
                    fm_rssi.append(value)
        elif mode == 'FM':
            state = p.get('state', action)
            if state in ('relaying_rf', 'relaying_ext'):
                if fm is None:
                    fm = timestamp
                    fm_direction = 'NET' if state == 'relaying_ext' else 'RF'
                    fm_callsign = identities.get(event_id, '') if fm_direction == 'NET' else ''
                    fm_rssi = []
            elif state in ('relaying_wait_rf', 'relaying_wait_ext', 'hang', 'listening', 'timeout_rf', 'timeout_wait_rf', 'timeout_ext', 'timeout_wait_ext'):
                if fm is not None:
                    start_dt, end_dt = dt(fm), dt(timestamp)
                    duration = max(0.0, (end_dt - start_dt).total_seconds()) if start_dt and end_dt else None
                    date, time = local_date_time(fm)
                    completed.append({
                        'date': date, 'time': time, 'mode': 'FM', 'direction': fm_direction,
                        'source': fm_callsign or 'FM', 'callsign': fm_callsign, 'name': '', 'destination': '',
                        'slot': None, 'duration': duration, 'ber': None,
                        'rssi': round(sum(fm_rssi) / len(fm_rssi)) if fm_rssi else None,
                        'loss': None, 'type': 'fm_net' if fm_direction == 'NET' else 'fm_rf', 'end_action': state,
                        '_timestamp': fm,
                    })
                    fm = None
                    fm_rssi = []
    completed.sort(key=lambda x: x['_timestamp'], reverse=True)
    for item in completed:
        item.pop('_timestamp', None)
    if fm is not None and fm_direction == 'NET':
        active[('FM', None)] = (fm, {'source': 'network', 'src_callsign': fm_callsign})
        fm = None
    return completed, active, fm


if __name__ == '__main__':
    history, active, fm = reconstruct()
    print('Completed sessions:', len(history))
    print('Open digital sessions:', len(active))
    print('Open FM RF interval:', bool(fm))
    for item in history[:15]:
        print(json.dumps(item, ensure_ascii=False))


def reconstruct_live(db=DB):
    cutoff = (
        datetime.now(timezone.utc) - timedelta(seconds=240)
    ).strftime('%Y-%m-%dT%H:%M:%S')

    active = {}

    events = list(read_events(db, since=cutoff))
    identities = match_fm_identities(events)

    for event_id, timestamp, mode, action, p in events:

        if mode in ('DMR', 'D-Star', 'YSF', 'P25', 'NXDN', 'M17'):
            slot = p.get('slot') if mode == 'DMR' else None
            key = (mode, slot)

            if action == 'start' or (mode == 'YSF' and action == 'late_entry'):
                active[key] = (timestamp, p)

            elif action in ('end', 'lost'):
                active.pop(key, None)

        elif mode == 'FM':
            state = p.get('state', action)
            key = ('FM', None)

            if state in ('relaying_rf', 'relaying_ext'):
                if key not in active:
                    active[key] = (
                        timestamp,
                        {
                            'source': 'rf' if state == 'relaying_rf' else 'network',
                            'src_callsign': identities.get(event_id, '') if state == 'relaying_ext' else ''
                        }
                    )

            elif state in (
                'relaying_wait_rf', 'relaying_wait_ext',
                'hang', 'listening',
                'timeout_rf', 'timeout_wait_rf',
                'timeout_ext', 'timeout_wait_ext'
            ):
                active.pop(key, None)

    return active, None
