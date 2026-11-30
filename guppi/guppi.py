#!/usr/bin/env python3
"""Poll a public ICS calendar and announce changes to an unencrypted Matrix room."""
import hashlib
import json
import os
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import quote
from urllib.request import Request, urlopen
from zoneinfo import ZoneInfo

from icalendar import Calendar


def fetch(url, *, token=None, payload=None, method='GET'):
    headers = {'User-Agent': 'GUPPI/1.0'}
    if token:
        headers['Authorization'] = 'Bearer ' + token
    data = None
    if payload is not None:
        headers['Content-Type'] = 'application/json'
        data = json.dumps(payload).encode()
    with urlopen(Request(url, data=data, headers=headers, method=method), timeout=30) as response:
        return response.read()


def events(raw):
    result = {}
    for event in Calendar.from_ical(raw).walk('VEVENT'):
        if not event.get('UID') or not event.get('DTSTART'):
            raise ValueError('Calendar event missing UID or DTSTART')
        # Recurring masters need expansion before they can be announced reliably.
        if event.get('RRULE') or event.get('RDATE'):
            raise ValueError('Recurring masters unsupported; use an expanded calendar')
        start = event.decoded('DTSTART')
        end = event.decoded('DTEND', start)
        today = datetime.now(ZoneInfo('America/Denver')).date()
        if (end.date() if isinstance(end, datetime) else end) < today:
            continue
        identity = str(event['UID']) + '/' + str(event.get('RECURRENCE-ID', ''))
        if identity in result:
            raise ValueError('Duplicate calendar event identity')
        result[identity] = {
            'title': str(event.get('SUMMARY', 'Untitled event')),
            'start': start.isoformat(),
            'location': str(event.get('LOCATION', '')),
            'url': str(event.get('URL', '')),
            'description': str(event.get('DESCRIPTION', '')),
            'status': str(event.get('STATUS', 'CONFIRMED')),
        }
    return result


def message(event, updated):
    start = event['start']
    if 'T' in start:
        dt = datetime.fromisoformat(start)
        if dt.tzinfo is not None:
            dt = dt.astimezone(ZoneInfo('America/Denver'))
        start = dt.strftime('%a, %b %d, %Y at %I:%M %p %Z').strip()
    heading = 'Event updated' if updated else 'Upcoming event (next 48 hours)'
    if event['status'] == 'CANCELLED':
        heading = 'Event cancelled'
    description = event['description']
    url = event['url'] if event['url'] not in description else ''
    return '\n'.join(filter(None, [f"{heading}: {event['title']}", start,
                                  event['location'], description, url]))


def starts_at(event):
    dt = datetime.fromisoformat(event['start'])
    return dt if dt.tzinfo else dt.replace(tzinfo=ZoneInfo('America/Denver'))


def relevant(event):
    return {key: event[key] for key in ('start', 'location', 'status')}


def due(event, now):
    return now <= starts_at(event) <= now + timedelta(hours=48)


def plan(current, saved, now):
    """Track announcements, not every calendar edit. Migrate legacy state quietly."""
    if saved is None:
        announced = {}
    elif saved.get('version') == 2:
        announced = saved['announced'].copy()
    else:
        # Existing near-term events were already visible under the old policy.
        announced = {uid: event for uid, event in saved.items() if due(event, now)}
    pending = []
    for uid, event in sorted(current.items()):
        old = announced.get(uid)
        if old is None or old.get('_waiting_for_reminder', False):
            if due(event, now) and event['status'] != 'CANCELLED':
                pending.append((uid, event, False))
        elif relevant(old) != relevant(event):
            # Ignore expired events, except a newly reported cancellation.
            if starts_at(event) >= now or (event['status'] == 'CANCELLED'
                                         and old['status'] != 'CANCELLED'):
                pending.append((uid, event, True))
    return announced, pending


def main():
    base = os.environ['GUPPI_HOMESERVER'].rstrip('/')
    room = quote(os.environ['GUPPI_ROOM_ID'], safe='')
    token = Path(os.environ['GUPPI_TOKEN_FILE']).read_text().strip()
    state_path = Path(os.environ['GUPPI_STATE_FILE'])
    current = events(fetch(os.environ['GUPPI_FEED_URL']))
    # Refuse encrypted rooms rather than accidentally posting plaintext into one.
    state = json.loads(fetch(f'{base}/_matrix/client/v3/rooms/{room}/state', token=token))
    if any(item['type'] == 'm.room.encryption' for item in state):
        raise ValueError('GUPPI requires an unencrypted room')
    previous = json.loads(state_path.read_text()) if state_path.exists() else None
    now = datetime.now(ZoneInfo('America/Denver'))
    announced, pending = plan(current, previous, now)
    for uid, event, updated in pending:
        # Relevant-field transactions ignore cosmetic edits during retries.
        digest = hashlib.sha256(json.dumps(
            [uid, relevant(event), updated], sort_keys=True).encode()).hexdigest()
        response = json.loads(fetch(
            f'{base}/_matrix/client/v3/rooms/{room}/send/m.room.message/guppi-{digest}',
            token=token, method='PUT',
            payload={'msgtype': 'm.notice', 'body': message(event, updated)}))
        if not response.get('event_id'):
            raise ValueError('Matrix response missing event_id')
        announced[uid] = dict(event)
        if updated and starts_at(event) > now + timedelta(hours=48):
            # Announce the move once, then stay quiet until its new window.
            announced[uid]['_waiting_for_reminder'] = True
    # Retain history for a year to avoid repeats if feeds temporarily omit events.
    announced = {uid: event for uid, event in announced.items()
                 if starts_at(event) >= now - timedelta(days=365)}
    state_path.parent.mkdir(parents=True, exist_ok=True)
    temporary = state_path.with_suffix('.tmp')
    temporary.write_text(json.dumps({'version': 2, 'announced': announced}, sort_keys=True))
    temporary.replace(state_path)


if __name__ == '__main__':
    main()
