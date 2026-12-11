"""Named Interview Desk users configured by the site owner."""

import hashlib
import json
import os
import re

from werkzeug.security import check_password_hash


def configured_staff():
    raw = os.getenv('INTERVIEW_DESK_STAFF', '{}')
    try:
        accounts = json.loads(raw)
    except ValueError:
        raise RuntimeError('INTERVIEW_DESK_STAFF must be a JSON object.') from None
    if not isinstance(accounts, dict) or not all(
        name == name.strip().casefold() and 1 <= len(name) <= 254 and name != 'owner'
        and isinstance(password_hash, str)
        and re.fullmatch(r'scrypt:32768:8:1\$[a-zA-Z0-9]{16,64}\$[a-f0-9]{128}', password_hash)
        for name, password_hash in accounts.items()
    ):
        raise RuntimeError('INTERVIEW_DESK_STAFF requires named users and Werkzeug scrypt hashes.')
    return accounts


def credential_version(password_hash):
    return hashlib.sha256(password_hash.encode()).hexdigest()


def authenticate_staff(accounts, username, password):
    password_hash = accounts.get(username)
    if password_hash and 0 < len(password) <= 1024 and check_password_hash(password_hash, password):
        return credential_version(password_hash)
    return None
