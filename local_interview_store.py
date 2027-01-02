"""Durable, loopback-only Interview Desk storage."""
from contextlib import closing, contextmanager
from copy import deepcopy
from datetime import date, datetime
import json
import os
from secrets import token_urlsafe
import sqlite3

from brief_assignments import BriefAssignments, initialize_assignments
from interview_storage import FighterBrief, Interview, InterviewStore, PublishedInterview


class LocalInterviewStore(InterviewStore):
    def __init__(self, path, events):
        super().__init__('', events)
        self.path = path
        # On POSIX the private file should be readable only by its creator.
        # Windows inherits the user's workspace permissions.
        os.close(os.open(path, os.O_CREAT | os.O_RDWR, 0o600))
        with self.transaction(write=True) as conn:
            initialize_assignments(conn)
            conn.execute('CREATE TABLE IF NOT EXISTS desk_secrets (name TEXT PRIMARY KEY, value TEXT NOT NULL)')
            row = conn.execute("SELECT value FROM desk_secrets WHERE name='signing_key'").fetchone()
            self.signing_key = row[0] if row else token_urlsafe(48)
            if not row:
                conn.execute("INSERT INTO desk_secrets VALUES ('signing_key', ?)", (self.signing_key,))
            conn.execute('''CREATE TABLE IF NOT EXISTS fighter_briefs (
                event TEXT NOT NULL, fighter TEXT NOT NULL, opponent TEXT NOT NULL, brief TEXT NOT NULL,
                verified_on TEXT, PRIMARY KEY (event, fighter))''')
            conn.execute('''CREATE TABLE IF NOT EXISTS interviews (
                event TEXT NOT NULL, fighter TEXT NOT NULL, opponent TEXT NOT NULL,
                expires TEXT NOT NULL, details TEXT NOT NULL, PRIMARY KEY (event, fighter, opponent))''')
            conn.executemany('INSERT OR IGNORE INTO fighter_briefs VALUES (?, ?, ?, ?, NULL)',
                             [(slug, name, brief.opponent, brief.text) for slug, briefs in self._briefs.items()
                              for name, brief in briefs.items()])

    @contextmanager
    def transaction(self, write=False):
        with closing(sqlite3.connect(self.path, timeout=10)) as conn, conn:
            if write:
                # Hold the write lock across the read/check/write (e.g. the invite cap or redemption).
                conn.execute('BEGIN IMMEDIATE')
            yield conn

    @contextmanager
    def card(self, slug, write=False):
        with self.transaction(write) as conn:
            rows = conn.execute('SELECT fighter, opponent, expires, details FROM interviews WHERE event=?', (slug,))
            entries = {(fighter, opponent): Interview.from_storage(fighter, opponent, datetime.fromisoformat(expires),
                                                                    json.loads(details))
                       for fighter, opponent, expires, details in rows}
            original = deepcopy(entries) if write else {}
            yield entries
            if write:
                for pair, item in entries.items():
                    if item == original.get(pair):
                        continue
                    conn.execute('''INSERT INTO interviews VALUES (?, ?, ?, ?, ?)
                        ON CONFLICT(event, fighter, opponent) DO UPDATE SET expires=excluded.expires,
                        details=excluded.details''', (slug, *pair, item.expires.isoformat(), json.dumps(item.storage_details())))

    def due_voice_sessions(self, now, limit=24):
        with self.transaction() as conn:
            return conn.execute("""SELECT event, fighter, opponent, json_extract(details,'$.voice_session_id')
                FROM interviews WHERE json_extract(details,'$.voice_hangup_at') <= ?
                ORDER BY json_extract(details,'$.voice_hangup_at') LIMIT ?""", (now, limit)).fetchall()

    def article_jobs(self, now, limit=12, *, writing_enabled=True):
        with self.transaction() as conn:
            return conn.execute("""SELECT event, fighter, opponent FROM interviews
                WHERE json_extract(details,'$.status') = 'Draft ready'
                  AND (json_extract(details,'$.article_state') = 'written'
                       OR (? AND json_extract(details,'$.article_state') = 'queued'))
                  AND json_extract(details,'$.article_run_after') <= ?
                ORDER BY (json_extract(details,'$.article_state') <> 'written'),
                         json_extract(details,'$.article_run_after'), event, fighter, opponent
                LIMIT ?""", (writing_enabled, now, limit)).fetchall()

    def desk_interviews(self):
        with self.transaction() as conn:
            rows = conn.execute("""SELECT event,
                COALESCE(NULLIF(json_extract(details,'$.coach_name'),''), json_extract(details,'$.fighter'), fighter),
                COALESCE(json_extract(details,'$.interview_kind'),'fighter'), json_extract(details,'$.status'),
                json_extract(details,'$.invited_at'), expires, json_extract(details,'$.revoked_at'), opponent
                FROM interviews""").fetchall()
        return [(*fields, datetime.fromisoformat(expires), revoked, opponent)
                for *fields, expires, revoked, opponent in rows]

    def publications(self, slug=None, *, with_corners=False):
        turns_column = 'NULL'
        if slug and with_corners:
            turns_column = """CASE WHEN coalesce(json_extract(details,'$.interview_kind'),'fighter')='fighter'
                AND instr(json_extract(details,'$.body'),'“')>0 THEN json_extract(details,'$.transcript') END"""
        sql = f"""SELECT event, coalesce(json_extract(details,'$.fighter'),fighter), coalesce(json_extract(details,'$.opponent'),opponent),
                         json_extract(details,'$.title'), json_extract(details,'$.body'),
                         json_extract(details,'$.published_at'), coalesce(json_extract(details,'$.interview_kind'),'fighter'),
                         {turns_column}, coalesce(json_extract(details,'$.coach_name'),''),
                         coalesce(json_extract(details,'$.guest_id'),''), coalesce(json_extract(details,'$.guest_role'),''),
                         coalesce(json_extract(details,'$.sport'),''), coalesce(json_extract(details,'$.staff_pen_name'),''),
                         coalesce(json_extract(details,'$.coverage_state'),'ca')
                  FROM interviews WHERE json_extract(details,'$.status')='Published'"""
        with self.transaction() as conn:
            rows = conn.execute(sql + (' AND event=?' if slug is not None else '') +
                                " ORDER BY coalesce(json_extract(details,'$.published_at'),'') DESC, event DESC, fighter DESC",
                                (slug,) if slug is not None else ())
            return [(event, PublishedInterview.from_publication(*fields, json.loads(turns) if turns else None,
                                                               coach, guest_id, role, sport, byline, state))
                    for event, *fields, turns, coach, guest_id, role, sport, byline, state in rows]

    def stored_briefs(self, slug):
        with self.transaction() as conn:
            rows = conn.execute('SELECT fighter,opponent,brief,verified_on FROM fighter_briefs WHERE event=?', (slug,))
            return {fighter: FighterBrief(opponent, text, date.fromisoformat(day) if day else None)
                    for fighter, opponent, text, day in rows}

    def desk_briefs(self, slugs):
        if not slugs:
            return {}
        with self.transaction() as conn:
            rows = conn.execute('''SELECT event, fighter, opponent, brief, verified_on FROM fighter_briefs
                WHERE event IN (SELECT value FROM json_each(?))''', (json.dumps(list(slugs)),)).fetchall()
        return {(slug, fighter, opponent): FighterBrief(opponent, text, date.fromisoformat(day) if day else None)
                for slug, fighter, opponent, text, day in rows if text.strip()}

    def submit_briefs(self, slug, updates):
        with self.transaction(write=True) as conn:
            rows = [(slug, fighter, brief.opponent, brief.text, brief.verified_on.isoformat())
                    for fighter, brief in updates.items()]
            return conn.executemany('''INSERT INTO fighter_briefs VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(event, fighter) DO UPDATE SET opponent=excluded.opponent,
                brief=excluded.brief, verified_on=excluded.verified_on
                WHERE (fighter_briefs.verified_on IS NULL OR fighter_briefs.verified_on <= excluded.verified_on)
                AND (fighter_briefs.opponent,fighter_briefs.brief,fighter_briefs.verified_on)
                     IS NOT (excluded.opponent,excluded.brief,excluded.verified_on)''', rows).rowcount

    def replace_brief(self, slug, fighter, previous, replacement):
        day = replacement.verified_on.isoformat() if replacement.verified_on else None
        with self.transaction(write=True) as conn:
            if previous is None:
                result = conn.execute('''INSERT INTO fighter_briefs VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(event, fighter) DO UPDATE SET opponent=excluded.opponent, brief=excluded.brief,
                    verified_on=excluded.verified_on WHERE fighter_briefs.opponent <> excluded.opponent''',
                    (slug, fighter, replacement.opponent, replacement.text, day))
            else:
                result = conn.execute('''UPDATE fighter_briefs SET brief=?,verified_on=?
                    WHERE event=? AND fighter=? AND opponent=? AND brief=? AND verified_on IS ?''',
                    (replacement.text, day, slug, fighter, previous.opponent, previous.text,
                     previous.verified_on.isoformat() if previous.verified_on else None))
            return result.rowcount == 1

    @contextmanager
    def _assignments(self, *, write=False):
        with self.transaction(write=write) as conn:
            yield BriefAssignments(conn)

    def _write_missing_briefs(self, conn, slug, updates, previous):
        saved = []
        for fighter, brief in sorted(updates.items()):
            snapshot = previous.get(fighter)
            if snapshot is None:
                row = conn.execute('''INSERT INTO fighter_briefs VALUES (?, ?, ?, ?, ?)
                    ON CONFLICT(event, fighter) DO NOTHING RETURNING fighter''',
                    (slug, fighter, brief.opponent, brief.text, brief.verified_on.isoformat())).fetchone()
            else:
                row = conn.execute('''UPDATE fighter_briefs SET opponent=?, brief=?, verified_on=?
                    WHERE event=? AND fighter=? AND opponent=? AND brief=? AND verified_on IS ?
                    RETURNING fighter''',
                    (brief.opponent, brief.text, brief.verified_on.isoformat(), slug, fighter,
                     snapshot.opponent, snapshot.text,
                     snapshot.verified_on.isoformat() if snapshot.verified_on else None)).fetchone()
            if row:
                saved.append(row[0])
        return saved
