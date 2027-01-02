"""Storage for the local Interview Desk and private fighter briefs."""

from contextlib import contextmanager
from copy import deepcopy
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta, timezone
from hashlib import sha256
import json
import os
from pathlib import Path
from secrets import token_urlsafe
import sqlite3
from threading import RLock
from unicodedata import normalize
from zoneinfo import ZoneInfo

import psycopg
from psycopg.types.json import Jsonb
from brief_assignments import BriefAssignments, initialize_assignments
from nationwide_store import new_staff_byline
from regional_corners import verified_corner

STANDALONE_SLUG = 'standalone'
MAX_STANDALONE_MINUTES = 120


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


def california_publication_day(timestamp):
    if timestamp:
        return datetime.fromisoformat(timestamp).astimezone(ZoneInfo('America/Los_Angeles')).date()


class InterviewIdentity:
    @property
    def participant_name(self):
        return self.coach_name if self.interview_kind == 'coach' else self.fighter

    @property
    def speaker(self):
        if self.interview_kind == 'standalone':
            return 'Guest'
        return self.interview_kind.capitalize()

    @property
    def article_kind(self):
        return {'coach': 'Coach interview', 'promoter': 'Promoter Preview'}.get(self.interview_kind, 'Interview')

    @property
    def storage_pair(self):
        if self.interview_kind in ('standalone', 'demo'):
            return '', self.guest_id
        if self.interview_kind == 'coach':
            name = ' '.join(normalize('NFKC', self.coach_name).split()).casefold()
            identity = json.dumps([self.fighter, self.opponent, name], ensure_ascii=False).encode()
            # Fighter and promoter records always have a real name in the first key column.
            return '', sha256(identity).hexdigest()
        return self.fighter, self.opponent


@dataclass(frozen=True)
class PublishedInterview(InterviewIdentity):
    fighter: str
    opponent: str
    title: str
    body: str
    published_at: str | None
    interview_kind: str = 'fighter'
    corner_quote: str = ''
    corner_answered: bool = False
    coach_name: str = ''
    guest_id: str = ''
    guest_role: str = ''
    sport: str = ''
    staff_pen_name: str = ''
    coverage_state: str = 'ca'

    @classmethod
    def from_publication(cls, fighter, opponent, title, body, published_at, kind, transcript=None,
                         coach_name='', guest_id='', guest_role='', sport='', staff_pen_name='', coverage_state='ca'):
        quote, answered = verified_corner(body, transcript) if kind == 'fighter' and transcript else ('', False)
        return cls(fighter, opponent, title, body, published_at, kind, quote, answered, coach_name,
                   guest_id, guest_role, sport, staff_pen_name, coverage_state)

    @property
    def published_on(self):
        return california_publication_day(self.published_at)


@dataclass
class Interview(InterviewIdentity):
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
    invited_at: str | None = None
    drafted_at: str | None = None
    revoked_at: str | None = None
    auto_publish_consent: bool = False
    publish_after: str | None = None
    article_state: str = ''
    article_run_after: str | None = None
    article_attempts: int = 0
    interview_kind: str = 'fighter'
    interview_minutes: int = 5
    promoter_briefing: str = ''
    voice_hangup_at: float | None = None
    transcript_sequence: int = 0
    recovery_browser: str = ''
    article_card: dict | None = None
    coach_name: str = ''
    guest_id: str = ''
    guest_role: str = ''
    topic: str = ''
    sport: str = ''
    demo_reusable: bool = False
    demo_memory: str = ''
    demo_first_opened_at: str | None = None
    demo_last_opened_at: str | None = None
    submitted_by: str = ''
    submission_fingerprint: str = ''
    source_summary: str = ''
    source_transcript: str = ''
    staff_pen_name: str = ''
    # Standalone interviews published before state selection belonged to California.
    coverage_state: str = 'ca'

    def publish(self, timestamp):
        self.status = 'Published'
        self.published_at = self.published_at or timestamp
        self.staff_pen_name = self.staff_pen_name or new_staff_byline()

    @classmethod
    def from_storage(cls, fighter, opponent, expires, details):
        return cls(**{'fighter': fighter, 'opponent': opponent, **details}, expires=expires)

    def storage_details(self):
        details = asdict(self)
        del details['expires']
        if not self.staff_pen_name:
            del details['staff_pen_name']
        if not self.submitted_by:
            for field_name in ('submitted_by', 'submission_fingerprint', 'source_summary', 'source_transcript'):
                del details[field_name]
        if self.interview_kind not in ('coach', 'standalone', 'demo'):
            del details['fighter'], details['opponent']
        if self.interview_kind != 'standalone':
            for field_name in ('guest_role', 'topic', 'sport', 'coverage_state'):
                del details[field_name]
            if self.interview_kind != 'demo':
                del details['guest_id']
                del details['demo_first_opened_at'], details['demo_last_opened_at']
        if not self.demo_reusable:
            del details['demo_reusable'], details['demo_memory']
        return details

    @property
    def published_on(self) -> date | None:
        return california_publication_day(self.published_at)

    @property
    def can_release_unstarted(self):
        return (self.status == 'In progress' and not self.revoked_at and not self.voice_start_requested
                and not self.voice_session_id and not self.transcript)

    @property
    def can_retry_writer(self):
        # A missing key previously halted unstarted jobs at their original writing time.
        # A completed draft held at its publication deadline needs an editorial decision.
        return bool(self.status == 'Draft ready' and self.auto_publish_consent and self.publish_after and
                    (self.article_state == 'writer_failed' or
                     self.article_state == 'review' and self.article_attempts == 0 and
                     self.article_run_after and self.article_run_after < self.publish_after))

    @property
    def expired(self):
        return self.revoked_at is not None or (
            self.interview_kind != 'demo' and self.status == 'Invited' and datetime.now(timezone.utc) >= self.expires)


def reserved_fighter_spots(entries):
    return sum(item.interview_kind in ('fighter', 'coach') and not item.expired for item in entries.values())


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
        self._lock = RLock()
        self._assignment_db = None
        if not database_url:
            return
        with self._connect() as conn:
            conn.execute("SELECT pg_advisory_xact_lock(hashtextextended('hotdog-interview-schema', 0))")
            initialize_assignments(conn)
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
            conn.execute("""CREATE INDEX IF NOT EXISTS interview_due_voice_cutoffs ON amateur_interviews
                (((details->>'voice_hangup_at')::double precision)) WHERE details->>'voice_hangup_at' IS NOT NULL""")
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

    def desk_interviews(self):
        if self.database_url:
            with self._connect() as conn:
                return conn.execute("""SELECT event_slug, COALESCE(NULLIF(details->>'coach_name',''), details->>'fighter', fighter),
                    COALESCE(details->>'interview_kind','fighter'), details->>'status', details->>'invited_at', expires_at,
                    details->>'revoked_at', opponent FROM amateur_interviews""").fetchall()
        with self._lock:
            return [(slug, item.participant_name, item.interview_kind, item.status,
                     item.invited_at, item.expires, item.revoked_at, item.opponent)
                    for slug, entries in self._previews.items() for item in entries.values()]

    def publications(self, slug=None, *, with_corners=False):
        """Return public article fields even after the original bout leaves the roster."""
        if self.database_url:
            turns_column = 'NULL'
            if slug and with_corners:
                turns_column = """CASE WHEN COALESCE(details->>'interview_kind','fighter')='fighter'
                    AND strpos(details->>'body','“')>0 THEN details->'transcript' END"""
            query = f"""SELECT event_slug, COALESCE(details->>'fighter', fighter), COALESCE(details->>'opponent', opponent),
                               details->>'title', details->>'body', details->>'published_at',
                               COALESCE(details->>'interview_kind','fighter'), {turns_column}, COALESCE(details->>'coach_name',''),
                               COALESCE(details->>'guest_id',''), COALESCE(details->>'guest_role',''), COALESCE(details->>'sport',''),
                               COALESCE(details->>'staff_pen_name',''), COALESCE(details->>'coverage_state','ca')
                        FROM amateur_interviews WHERE details->>'status' = 'Published'"""
            with self._connect() as conn:
                rows = conn.execute(query + (' AND event_slug = %s' if slug else ''),
                                    (slug,) if slug else ()).fetchall()
            items = [(event_slug, PublishedInterview.from_publication(*fields)) for event_slug, *fields in rows]
        else:
            with self._lock:
                items = [(event_slug, PublishedInterview.from_publication(item.fighter, item.opponent, item.title, item.body,
                          item.published_at, item.interview_kind, item.transcript if slug and with_corners else None,
                          item.coach_name, item.guest_id, item.guest_role, item.sport, item.staff_pen_name,
                          item.coverage_state))
                         for event_slug, entries in self._previews.items() if slug is None or event_slug == slug
                         for item in entries.values() if item.status == 'Published']
        return sorted(items, key=lambda row: (row[1].published_at or '', row[0], row[1].fighter), reverse=True)

    def stored_briefs(self, slug):
        if self.database_url:
            with self._connect() as conn:
                rows = conn.execute('''SELECT fighter, brief, opponent, verified_on FROM amateur_fighter_briefs
                    WHERE event_slug = %s''', (slug,)).fetchall()
            briefs = {fighter: FighterBrief(opponent, text, day) for fighter, text, opponent, day in rows}
        else:
            with self._lock:
                briefs = self._briefs.get(slug, {}).copy()
        return briefs

    def brief_records(self, slug, opponents=None):
        briefs = self.stored_briefs(slug)
        if opponents is None:
            opponents = self._opponents.get(slug, {})
        return {fighter: brief for fighter, brief in briefs.items()
                if brief.opponent == opponents.get(fighter)}

    def briefs(self, slug, opponents=None):
        return {fighter: brief.text for fighter, brief in self.brief_records(slug, opponents).items()}

    def desk_briefs(self, slugs):
        if not slugs:
            return {}
        if self.database_url:
            with self._connect() as conn:
                rows = conn.execute('''SELECT event_slug, fighter, opponent, brief, verified_on
                    FROM amateur_fighter_briefs WHERE event_slug = ANY(%s::text[])''', (list(slugs),)).fetchall()
            return {(slug, fighter, opponent): FighterBrief(opponent, text, day)
                    for slug, fighter, opponent, text, day in rows if text.strip()}
        with self._lock:
            return {(slug, fighter, brief.opponent): brief
                    for slug in slugs for fighter, brief in self._briefs.get(slug, {}).items() if brief.text.strip()}

    def submit_briefs(self, slug, updates):
        """Upsert matched briefs and ignore stale or unchanged submissions."""
        if not self.database_url:
            with self._lock:
                previous = self._briefs.setdefault(slug, {})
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

    def replace_brief(self, slug, fighter, previous, replacement):
        """Save an owner's correction only if the displayed fighter brief is still current."""
        if not self.database_url:
            with self._lock:
                briefs = self._briefs.setdefault(slug, {})
                current = briefs.get(fighter)
                if current and current.opponent != replacement.opponent:
                    current = None
                if current != previous:
                    return False
                briefs[fighter] = replacement
                return True
        with self._connect() as conn:
            if previous is None:
                # A row for an older opponent is not a brief for this matchup.
                result = conn.execute('''INSERT INTO amateur_fighter_briefs
                    (event_slug, fighter, opponent, brief, verified_on) VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (event_slug, fighter) DO UPDATE SET opponent=EXCLUDED.opponent,
                    brief=EXCLUDED.brief, verified_on=EXCLUDED.verified_on
                    WHERE amateur_fighter_briefs.opponent <> EXCLUDED.opponent''',
                    (slug, fighter, replacement.opponent, replacement.text, replacement.verified_on))
            else:
                result = conn.execute('''UPDATE amateur_fighter_briefs SET brief=%s, verified_on=%s
                    WHERE event_slug=%s AND fighter=%s AND opponent=%s AND brief=%s
                    AND verified_on IS NOT DISTINCT FROM %s''',
                    (replacement.text, replacement.verified_on, slug, fighter, previous.opponent,
                     previous.text, previous.verified_on))
            return result.rowcount == 1

    @contextmanager
    def _assignments(self, *, write=False):
        if self.database_url:
            with self._connect() as conn:
                if write:
                    # Serialize just the reservation / save step across web processes.
                    conn.execute("SELECT pg_advisory_xact_lock(hashtextextended('hotdog-brief-assignments', 0))")
                yield BriefAssignments(conn, postgres=True)
            return
        with self._lock:
            if self._assignment_db is None:
                self._assignment_db = sqlite3.connect(':memory:', check_same_thread=False)
                initialize_assignments(self._assignment_db)
            with self._assignment_db as conn:
                yield BriefAssignments(conn)

    def claim_briefs(self, cards, contributor, limit):
        with self._assignments(write=True) as assignments:
            # Recheck after acquiring the lock so an intervening submit cannot be assigned again.
            saved = self.desk_briefs([card['event'] for card in cards])
            return assignments.claim(cards, contributor, limit, saved)

    def release_briefs(self, contributor, claim_id, defer_hours):
        with self._assignments(write=True) as assignments:
            return assignments.release(contributor, claim_id, defer_hours)

    def brief_contributors(self, slug):
        current = self.stored_briefs(slug)
        with self._assignments() as assignments:
            return {fighter: contributor for fighter, opponent, contributor in assignments.execute(
                """SELECT fighter, opponent, contributor FROM fighter_brief_assignments
                   WHERE event_slug=? AND status='submitted'""", (slug,))
                if fighter in current and current[fighter].opponent == opponent}

    def brief_assignment_totals(self):
        with self._assignments() as assignments:
            return assignments.totals()

    def submit_missing_briefs(self, slug, updates, previous, *, contributor, claim_id=None):
        """Atomically apply a batch only where the previously read brief still matches."""
        with self._assignments(write=True) as assignments:
            pending = assignments.permitted(slug, updates, contributor, claim_id)
            saved = self._write_missing_briefs(assignments.conn, slug, pending, previous)
            assignments.record(slug, saved, pending, contributor, claim_id)
            return saved

    def _write_missing_briefs(self, conn, slug, updates, previous):
        if not self.database_url:
            existing = self._briefs.setdefault(slug, {})
            saved = {fighter: brief for fighter, brief in updates.items()
                     if existing.get(fighter) == previous.get(fighter)}
            existing.update(saved)
            return list(saved)
        saved = []
        for fighter, brief in sorted(updates.items()):
            snapshot = previous.get(fighter)
            if snapshot is None:
                row = conn.execute('''INSERT INTO amateur_fighter_briefs
                    (event_slug, fighter, opponent, brief, verified_on) VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (event_slug, fighter) DO NOTHING RETURNING fighter''',
                    (slug, fighter, brief.opponent, brief.text, brief.verified_on)).fetchone()
            else:
                row = conn.execute('''UPDATE amateur_fighter_briefs SET opponent=%s, brief=%s, verified_on=%s
                    WHERE event_slug=%s AND fighter=%s AND opponent=%s AND brief=%s
                    AND verified_on IS NOT DISTINCT FROM %s RETURNING fighter''',
                    (brief.opponent, brief.text, brief.verified_on, slug, fighter,
                     snapshot.opponent, snapshot.text, snapshot.verified_on)).fetchone()
            if row:
                saved.append(row[0])
        return saved

    def due_voice_sessions(self, now, limit=24):
        """Only new, confirmed sessions have a durable provider cutoff."""
        if not self.database_url:
            with self._lock:
                due = [(item.voice_hangup_at, slug, *pair, item.voice_session_id)
                       for slug, entries in self._previews.items() for pair, item in entries.items()
                       if item.voice_hangup_at is not None and item.voice_hangup_at <= now]
            return [row[1:] for row in sorted(due)[:limit]]
        with self._connect() as conn:
            return conn.execute("""SELECT event_slug, fighter, opponent, details->>'voice_session_id'
                FROM amateur_interviews WHERE details->>'voice_hangup_at' IS NOT NULL
                AND (details->>'voice_hangup_at')::double precision <= %s
                ORDER BY (details->>'voice_hangup_at')::double precision LIMIT %s""", (now, limit)).fetchall()

    def article_jobs(self, now, limit=12, *, writing_enabled=True):
        """Discover due jobs. Claim and finish each within the existing card transaction."""
        states = ['written', 'queued'] if writing_enabled else ['written']
        if not self.database_url:
            with self._lock:
                jobs = [(item.article_state != 'written', item.article_run_after, slug, *pair)
                        for slug, items in self._previews.items() for pair, item in items.items()
                        if item.status == 'Draft ready' and item.article_state in states
                        and item.article_run_after and item.article_run_after <= now]
            return [tuple(job[2:]) for job in sorted(jobs)[:limit]]
        with self._connect() as conn:
            return conn.execute("""SELECT event_slug, fighter, opponent FROM amateur_interviews
                WHERE details->>'status' = 'Draft ready' AND details->>'article_state' = ANY(%s::text[])
                  AND details->>'article_run_after' <= %s
                ORDER BY (details->>'article_state' <> 'written'), details->>'article_run_after'
                LIMIT %s""", (states, now, limit)).fetchall()

    @contextmanager
    def card(self, slug, write=False):
        """Read the event or atomically commit its changed interviews."""
        if not self.database_url:
            with self._lock:
                items = deepcopy(self._previews.get(slug, {}))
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
            items = {(fighter, opponent): Interview.from_storage(fighter, opponent, expires, details)
                     for fighter, opponent, expires, details in rows}
            originals = deepcopy(items) if write else {}
            yield items
            if not write:
                return
            for key, item in items.items():
                if item == originals.get(key):
                    continue
                conn.execute('''INSERT INTO amateur_interviews (event_slug, fighter, opponent, expires_at, details)
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (event_slug, fighter, opponent) DO UPDATE
                    SET expires_at = EXCLUDED.expires_at, details = EXCLUDED.details''',
                    (slug, *key, item.expires, Jsonb(item.storage_details())))
