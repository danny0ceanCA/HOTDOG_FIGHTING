"""Anonymous picks for a confirmed pairing on a California Regional card."""

from contextlib import closing, contextmanager
from dataclasses import dataclass
from hashlib import sha256
import json
import re
import sqlite3
from threading import Lock
from unicodedata import normalize

import psycopg

from regional_consolidation import FURY_128, FURY_128_AMATEUR


@dataclass(frozen=True)
class Matchup:
    key: str
    red_id: str
    blue_id: str


def _identity(parts):
    return sha256(json.dumps(parts, ensure_ascii=False).encode()).hexdigest()[:24]


def _fighter_name(value):
    if not isinstance(value, str):
        return ''
    name = ' '.join(normalize('NFKC', value).casefold().split())
    label = name.replace('.', '')
    if (not any(character.isalpha() for character in name)
            or label in {'tba', 'tbd', 'tbc', 'bye', 'vacant', 'opponent', 'unknown', 'red corner', 'blue corner',
                         'to be determined', 'to be announced', 'to be confirmed', 'open', 'pending'}
            or re.search(r'\b(?:tbd|tba|tbc)\b', label)
            or re.match(r'(?:winner|loser) (?:of |bout\b|match\b)', label)):
        return ''
    return name


def matchup_for(red, blue):
    """The URL and ballot survive a card reorder or corner swap, but never an opponent change."""
    red, blue = _fighter_name(red), _fighter_name(blue)
    if not red or not blue or red == blue:
        return None
    return Matchup(_identity(sorted((red, blue))), _identity([red]), _identity([blue]))


class PollStore:
    def __init__(self, db_file, database_url=''):
        self.db_file = db_file
        self.database_url = database_url
        self._schema_ready = False
        self._schema_lock = Lock()

    @contextmanager
    def _connect(self):
        if self.database_url:
            with psycopg.connect(self.database_url, connect_timeout=8) as conn:
                yield conn
        else:
            with closing(sqlite3.connect(self.db_file, timeout=8)) as conn, conn:
                yield conn

    def _sql(self, statement):
        return statement.replace('?', '%s') if self.database_url else statement

    def _ensure_schema(self):
        if self._schema_ready:
            return
        with self._schema_lock:
            if self._schema_ready:
                return
            with self._connect() as conn:
                if self.database_url:
                    conn.execute("SELECT pg_advisory_xact_lock(hashtextextended('hotdog-bout-polls-schema', 0))")
                else:
                    conn.execute('BEGIN IMMEDIATE')
                conn.execute('''CREATE TABLE IF NOT EXISTS regional_bout_votes (
                    event_slug TEXT NOT NULL, matchup_key TEXT NOT NULL, voter_key TEXT NOT NULL,
                    pick TEXT NOT NULL, PRIMARY KEY (event_slug, matchup_key, voter_key)
                )''')
            self._schema_ready = True

    def vote(self, event_slug, matchup, voter_key, pick):
        """A retry or a changed pick updates one row, even from two simultaneous requests."""
        if not event_slug or not voter_key or pick not in (matchup.red_id, matchup.blue_id):
            raise ValueError('Choose a fighter on this matchup.')
        self._ensure_schema()
        with self._connect() as conn:
            # A ballot's anonymous voter ID is scoped to its original event.
            # Keep edits to an existing amateur pick on the original row.
            if event_slug == FURY_128 and conn.execute(self._sql(
                    '''SELECT 1 FROM regional_bout_votes
                    WHERE event_slug=? AND matchup_key=? AND voter_key=?'''),
                    (FURY_128_AMATEUR, matchup.key, _identity([FURY_128_AMATEUR, voter_key]))).fetchone():
                event_slug = FURY_128_AMATEUR
            conn.execute(self._sql('''INSERT INTO regional_bout_votes (event_slug, matchup_key, voter_key, pick)
                    VALUES (?, ?, ?, ?) ON CONFLICT (event_slug, matchup_key, voter_key)
                    DO UPDATE SET pick = excluded.pick'''),
                (event_slug, matchup.key, _identity([event_slug, voter_key]), pick))

    def tallies(self, event_slug, voter_key=''):
        """Get the counts and this visitor's pick for every bout in one database snapshot."""
        self._ensure_schema()
        with self._connect() as conn:
            owners = (FURY_128, FURY_128_AMATEUR) if event_slug == FURY_128 else (event_slug,)
            ids = [_identity([owner, voter_key]) if voter_key else '' for owner in owners]
            slots = ','.join('?' for _ in owners)
            rows = conn.execute(self._sql(f'''SELECT matchup_key, pick, COUNT(*),
                        MAX(CASE WHEN voter_key IN ({slots}) THEN 1 ELSE 0 END)
                    FROM regional_bout_votes WHERE event_slug IN ({slots}) GROUP BY matchup_key, pick'''),
                (*ids, *owners)).fetchall()
        result = {}
        for key, pick, votes, own_pick in rows:
            tally = result.setdefault(key, {'counts': {}, 'pick': None})
            tally['counts'][pick] = votes
            if own_pick:
                tally['pick'] = pick
        return result
