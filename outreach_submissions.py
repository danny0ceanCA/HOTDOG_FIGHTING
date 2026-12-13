"""Validation for sourced contact and matchup submissions from the desk or Cloud."""

import re
from urllib.parse import urlsplit

from regional_polls import matchup_for


EMAIL = re.compile(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")
CONTACT_TYPES = {'promoter': 'Direct promoter', 'state_program': 'State program referral', 'venue': 'Venue referral'}


def field(payload, key, maximum, required=False):
    value = payload.get(key, '')
    if not isinstance(value, str):
        raise ValueError(f'{key} must be text.')
    value = value.strip()
    if len(value) > maximum or (required and not value) or any(ord(c) < 32 for c in value):
        raise ValueError(f'Invalid {key}.')
    return value


def https_url(payload, key, required=False):
    value = field(payload, key, 1000, required)
    if value:
        parsed = urlsplit(value)
        if (not value.lower().startswith('https://') or not parsed.hostname or parsed.username or parsed.password
                or any(c.isspace() or c == '\\' for c in value)):
            raise ValueError(f'{key} must be an HTTPS link.')
    return value


def instagram(payload, key):
    value = field(payload, key, 31).removeprefix('@')
    if value and not re.fullmatch(r'[A-Za-z0-9_.]{1,30}', value):
        raise ValueError(f'{key} must be an Instagram handle.')
    return value


def contact_submission(payload):
    kind = field(payload, 'kind', 20, True)
    if kind not in CONTACT_TYPES:
        raise ValueError('Choose promoter, state_program, or venue.')
    email = field(payload, 'email', 254)
    link = https_url(payload, 'contact_url')
    handle = instagram(payload, 'instagram')
    if email and not EMAIL.fullmatch(email):
        raise ValueError('Enter a single business email.')
    if not (email or link or handle):
        raise ValueError('Provide an email, Instagram handle, or official contact URL.')
    return dict(kind=kind, name=field(payload, 'name', 160, True), email=email, contact_url=link,
                instagram=handle, source_url=https_url(payload, 'source_url', True))


def lineup_submission(payload):
    rows = payload.get('bouts')
    if not isinstance(rows, list) or not 1 <= len(rows) <= 40 or not all(isinstance(r, dict) for r in rows):
        raise ValueError('Provide 1–40 confirmed bouts.')
    bouts = []
    seen = set()
    for row in rows:
        red, blue = field(row, 'red', 120, True), field(row, 'blue', 120, True)
        match = matchup_for(red, blue)
        if not match or match.red_id in seen or match.blue_id in seen:
            raise ValueError('Use confirmed fighter names once each. Leave pending or duplicate matchups out.')
        seen.update((match.red_id, match.blue_id))
        bouts.append(dict(red=red, blue=blue, details=field(row, 'details', 160),
                          red_instagram=instagram(row, 'red_instagram'), blue_instagram=instagram(row, 'blue_instagram')))
    return dict(source_url=https_url(payload, 'source_url', True), bouts=bouts)
