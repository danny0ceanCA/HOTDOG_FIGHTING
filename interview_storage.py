"""Storage for the local Interview Desk and private fighter briefs."""

from contextlib import contextmanager
from copy import deepcopy
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta, timezone
import os
from pathlib import Path
from secrets import token_urlsafe
from threading import Lock
from zoneinfo import ZoneInfo

import psycopg
from psycopg.types.json import Jsonb


def preview_storage_settings():
    path = Path(__file__).with_name('.env.interviews')
    values = {}
    if path.exists():
        for line in path.read_text(encoding='utf-8-sig').splitlines():
            name, separator, value = line.partition('=')
            if separator and name.strip() in ('INTERVIEW_DATABASE_URL', 'INTERVIEW_SESSION_KEY'):
                values[name.strip()] = value.strip()
    return (os.getenv('INTERVIEW_DATABASE_URL', values.get('INTERVIEW_DATABASE_URL', '')),
            os.getenv('INTERVIEW_SESSION_KEY', values.get('INTERVIEW_SESSION_KEY', '')))


@dataclass
class FighterBrief:
    opponent: str
    text: str
    verified_on: date | None = None


@dataclass
class Interview:
    fighter: str
    opponent: str
    nonce: str = field(default_factory=lambda: token_urlsafe(24))
    expires: datetime = field(default_factory=lambda: datetime.now(timezone.utc) + timedelta(days=7))
    status: str = 'Invited'
    consented_at: str = ''
    transcript: list[tuple[str, str]] = field(default_factory=list)
    voice_start_requested: bool = False
    voice_session_id: str = ''
    title: str = ''
    body: str = ''
    published_at: str | None = None

    @property
    def published_on(self) -> date | None:
        if not self.published_at:
            return None
        return datetime.fromisoformat(self.published_at).astimezone(ZoneInfo('America/Los_Angeles')).date()

    @property
    def expired(self):
        return self.status == 'Invited' and datetime.now(timezone.utc) >= self.expires


class InterviewStore:
    def __init__(self, database_url, events):
        self.database_url = database_url
        self._previews = {slug: {} for slug in events}
        self._opponents = {
            slug: {fighter: opponent for red, blue, _, _ in event['bouts']
                   for fighter, opponent in ((red, blue), (blue, red))}
            for slug, event in events.items()
        }
        self._briefs = {
            slug: {fighter: FighterBrief(self._opponents[slug][fighter], brief)
                   for fighter, brief in event.get('fighter_briefs', {}).items() if fighter in self._opponents[slug]}
            for slug, event in events.items()
        }
        self._lock = Lock()
        if not database_url:
            return
        with self._connect() as conn:
            conn.execute("SELECT pg_advisory_xact_lock(hashtextextended('hotdog-interview-schema', 0))")
            conn.execute('''CREATE TABLE IF NOT EXISTS amateur_fighter_briefs (
                event_slug text NOT NULL,
                fighter text NOT NULL,
                brief text NOT NULL,
                PRIMARY KEY (event_slug, fighter)
            )''')
            conn.execute('''ALTER TABLE amateur_fighter_briefs
                ADD COLUMN IF NOT EXISTS opponent text NOT NULL DEFAULT '',
                ADD COLUMN IF NOT EXISTS verified_on date''')
            conn.execute('''CREATE TABLE IF NOT EXISTS amateur_interviews (
                event_slug text NOT NULL,
                fighter text NOT NULL,
                opponent text NOT NULL,
                expires_at timestamptz NOT NULL,
                details jsonb NOT NULL,
                PRIMARY KEY (event_slug, fighter, opponent)
            )''')
            with conn.cursor() as cur:
                cur.executemany('''INSERT INTO amateur_fighter_briefs (event_slug, fighter, brief, opponent)
                    VALUES (%s, %s, %s, %s) ON CONFLICT (event_slug, fighter) DO UPDATE
                    SET opponent = EXCLUDED.opponent
                    WHERE amateur_fighter_briefs.opponent = '' AND amateur_fighter_briefs.verified_on IS NULL
                      AND amateur_fighter_briefs.brief = EXCLUDED.brief''',
                    [(slug, fighter, brief.text, brief.opponent) for slug, briefs in self._briefs.items()
                     for fighter, brief in briefs.items()])

    def _connect(self):
        return psycopg.connect(self.database_url, connect_timeout=8)

    def briefs(self, slug):
        if self.database_url:
            with self._connect() as conn:
                rows = conn.execute('''SELECT fighter, brief, opponent, verified_on FROM amateur_fighter_briefs
                    WHERE event_slug = %s''', (slug,)).fetchall()
            briefs = {fighter: FighterBrief(opponent, text, day) for fighter, text, opponent, day in rows}
        else:
            with self._lock:
                briefs = self._briefs[slug].copy()
        return {fighter: brief.text for fighter, brief in briefs.items()
                if brief.opponent == self._opponents[slug].get(fighter)}

    def submit_briefs(self, slug, updates):
        """Upsert matched briefs and ignore stale or unchanged submissions."""
        if not self.database_url:
            with self._lock:
                previous = self._briefs[slug]
                changed = {fighter: brief for fighter, brief in updates.items()
                           if fighter not in previous or not previous[fighter].verified_on
                           or (brief != previous[fighter] and brief.verified_on >= previous[fighter].verified_on)}
                previous.update(changed)
            return len(changed)
        with self._connect() as conn, conn.cursor() as cur:
            cur.executemany('''INSERT INTO amateur_fighter_briefs (event_slug, fighter, opponent, brief, verified_on)
                VALUES (%s, %s, %s, %s, %s) ON CONFLICT (event_slug, fighter) DO UPDATE
                SET opponent = EXCLUDED.opponent, brief = EXCLUDED.brief, verified_on = EXCLUDED.verified_on
                WHERE (amateur_fighter_briefs.verified_on IS NULL
                       OR amateur_fighter_briefs.verified_on <= EXCLUDED.verified_on)
                  AND (amateur_fighter_briefs.opponent, amateur_fighter_briefs.brief,
                       amateur_fighter_briefs.verified_on)
                      IS DISTINCT FROM (EXCLUDED.opponent, EXCLUDED.brief, EXCLUDED.verified_on)''',
                [(slug, fighter, brief.opponent, brief.text, brief.verified_on) for fighter, brief in updates.items()])
            return cur.rowcount

    @contextmanager
    def card(self, slug, write=False):
        """Read the event or atomically commit its changed interviews."""
        if not self.database_url:
            with self._lock:
                items = deepcopy(self._previews[slug])
                yield items
                if write:
                    self._previews[slug] = items
            return

        with self._connect() as conn:
            if write:
                # Serialize the invite limit and one-time redemption across processes.
                conn.execute('SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))', (slug,))
            rows = conn.execute('''SELECT fighter, opponent, expires_at, details
                FROM amateur_interviews WHERE event_slug = %s''', (slug,)).fetchall()
            items = {(fighter, opponent): Interview(fighter, opponent, expires=expires, **details)
                     for fighter, opponent, expires, details in rows}
            originals = deepcopy(items) if write else {}
            yield items
            if not write:
                return
            for key, item in items.items():
                if item == originals.get(key):
                    continue
                details = asdict(item)
                del details['fighter'], details['opponent'], details['expires']
                conn.execute('''INSERT INTO amateur_interviews (event_slug, fighter, opponent, expires_at, details)
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (event_slug, fighter, opponent) DO UPDATE
                    SET expires_at = EXCLUDED.expires_at, details = EXCLUDED.details''',
                    (slug, *key, item.expires, Jsonb(details)))
