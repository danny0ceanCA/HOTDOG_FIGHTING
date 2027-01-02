"""Shared storage for Regional event discovery and publication."""
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from hashlib import sha256
import json
from secrets import choice
import sqlite3
from zoneinfo import ZoneInfo

import psycopg

from regional_consolidation import FURY_128, FURY_128_AMATEUR


STATES = dict(zip(
    'al ak az ar ca co ct de fl ga hi id il in ia ks ky la me md ma mi mn ms mo mt ne nv nh nj nm ny nc nd oh ok or pa ri sc sd tn tx ut vt va wa wv wi wy'.split(),
    'Alabama|Alaska|Arizona|Arkansas|California|Colorado|Connecticut|Delaware|Florida|Georgia|Hawaii|Idaho|Illinois|Indiana|Iowa|Kansas|Kentucky|Louisiana|Maine|Maryland|Massachusetts|Michigan|Minnesota|Mississippi|Missouri|Montana|Nebraska|Nevada|New Hampshire|New Jersey|New Mexico|New York|North Carolina|North Dakota|Ohio|Oklahoma|Oregon|Pennsylvania|Rhode Island|South Carolina|South Dakota|Tennessee|Texas|Utah|Vermont|Virginia|Washington|West Virginia|Wisconsin|Wyoming'.split('|'),
    strict=True,
))
GAP_STATES = frozenset('ct de hi il ky me mi nh nm nc ri sd wy'.split())
DISCOVERY_DAYS = 90
EDITORIAL_DAYS = 40
OUTREACH_LEAD_DAYS = 7
MMA_LINEUP_EVIDENCE_VERSION = 2
OUTREACH_FOLLOW_UP_SECONDS = 3 * 24 * 60 * 60


def verified_lineup(lineup, state, sport):
    bouts = json.loads(lineup)
    if state in GAP_STATES and sport == 'mma':
        return [bout for bout in bouts if bout.get('evidence_version') == MMA_LINEUP_EVIDENCE_VERSION]
    return bouts


def _join_saved_divisions(lineups):
    """Keep both last-good rosters available until the first combined read."""
    main = lineups.get(FURY_128, [])
    amateur = lineups.get(FURY_128_AMATEUR, [])
    if not main or not amateur or any(row.get('combined_registry') for row in main):
        return lineups
    merged, fighters = [], set()
    for row in (*main, *amateur):
        pair = {row[k].casefold().strip() for k in ('red', 'blue') if row.get(k)}
        if len(pair) == 2 and fighters.isdisjoint(pair):
            merged.append(dict(row, number=len(merged) + 1))
            fighters.update(pair)
    if merged:
        lineups[FURY_128] = merged
    return lineups


STAFF_PEN_NAMES = ('Jorge Ramos', 'Tim Smith', 'Mike Thompson')
NEW_BYLINES_FROM = datetime.fromisoformat('2026-12-24T18:09:00+00:00')


def new_staff_byline():
    """Choose once at first publication. Store the result with the story."""
    return choice(STAFF_PEN_NAMES)


def worker_article(event_slug, story_slug, raw_story):
    article = json.loads(raw_story)
    # The launch guide is already stored in production. Preserve later editorial edits.
    if (event_slug == 'oh-event-ff18308814a623d307' and story_slug == 'event-guide'
            and 'To see where the corners split' in article.get('body', '')):
        from event_guides import reporting
        if revised := reporting().get(event_slug):
            article.update({field: revised[field] for field in ('title', 'summary', 'body')})
    if article.get('staff_pen_name'):
        return article
    # Older releases calculated the byline on read. Keep their original credit.
    identity = f'worker-byline:{event_slug}/{story_slug}'.encode('utf-8')
    published = datetime.fromisoformat(article['published_at']) if article.get('published_at') else None
    if published and published.tzinfo is None:
        published = published.replace(tzinfo=timezone.utc)
    names = STAFF_PEN_NAMES if published and published >= NEW_BYLINES_FROM else ('Aiden', 'Daniel')
    article['staff_pen_name'] = names[sha256(identity).digest()[0] % len(names)]
    return article


class NationwideStore:
    def __init__(self, database, *, sqlite=False, reuse_connection=False):
        self.database = database
        self.sqlite = sqlite
        # Only the single-threaded editorial loop owns a persistent connection.
        self._reuse_connection = reuse_connection
        self._connection = None

    def close(self):
        if self._connection is not None:
            self._connection.close()
            self._connection = None

    @contextmanager
    def scan_lock(self):
        """Hold a session lock across the scan without keeping a transaction open."""
        if self.sqlite:
            yield True
            return
        with psycopg.connect(self.database, connect_timeout=5, autocommit=True) as conn:
            yield conn.execute('SELECT pg_try_advisory_lock(172840912)').fetchone()[0]

    @contextmanager
    def transaction(self, *, write=False):
        if self.sqlite:
            with closing(sqlite3.connect(self.database, timeout=10)) as conn, conn:
                if write:
                    conn.execute('BEGIN IMMEDIATE')
                yield conn.execute
        elif self._reuse_connection:
            if self._connection is None or self._connection.closed:
                self._connection = psycopg.connect(self.database, connect_timeout=5, autocommit=True)
            try:
                with self._connection.transaction():
                    yield lambda query, params=(): self._connection.execute(query.replace('?', '%s'), params)
            except psycopg.Error:
                self.close()
                raise
        else:
            with psycopg.connect(self.database, connect_timeout=5) as conn:
                yield lambda query, params=(): conn.execute(query.replace('?', '%s'), params)

    def initialize(self):
        with self.transaction(write=True) as db:
            if not self.sqlite:
                db("SELECT pg_advisory_xact_lock(172840911)")
            db('''CREATE TABLE IF NOT EXISTS nationwide_scans (
                source TEXT PRIMARY KEY, checked BIGINT NOT NULL, status TEXT NOT NULL, count INTEGER)''')
            db('''CREATE TABLE IF NOT EXISTS nationwide_scan_retries (
                source TEXT PRIMARY KEY, attempts INTEGER NOT NULL, retry_at BIGINT NOT NULL)''')
            db('''CREATE TABLE IF NOT EXISTS nationwide_scan_runs (
                started BIGINT PRIMARY KEY, finished BIGINT NOT NULL, sources INTEGER NOT NULL,
                failed INTEGER NOT NULL)''')
            db('''CREATE TABLE IF NOT EXISTS nationwide_discovered (
                slug TEXT PRIMARY KEY, first_seen BIGINT NOT NULL)''')
            db('''CREATE TABLE IF NOT EXISTS nationwide_cards (
                slug TEXT PRIMARY KEY, state TEXT NOT NULL, sport TEXT NOT NULL, day TEXT NOT NULL,
                payload TEXT NOT NULL, fingerprint TEXT NOT NULL, checked BIGINT NOT NULL,
                next_check BIGINT NOT NULL, lease TEXT, lease_until BIGINT, status TEXT NOT NULL,
                story TEXT, published_at TEXT, attempts INTEGER NOT NULL DEFAULT 0)''')
            db('''CREATE INDEX IF NOT EXISTS nationwide_due
                ON nationwide_cards(status, next_check, day)''')
            db('''CREATE INDEX IF NOT EXISTS nationwide_check_time
                ON nationwide_cards(next_check, day)''')
            db('''CREATE TABLE IF NOT EXISTS nationwide_api_budget (
                month TEXT PRIMARY KEY, reserved INTEGER NOT NULL)''')
            db('''CREATE TABLE IF NOT EXISTS nationwide_lineups (
                slug TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, lineup TEXT NOT NULL, first_seen BIGINT NOT NULL)''')
            db('''CREATE TABLE IF NOT EXISTS nationwide_lineup_checks (
                slug TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, attempted BIGINT NOT NULL,
                succeeded BIGINT, status TEXT NOT NULL)''')
            db('''CREATE TABLE IF NOT EXISTS nationwide_outreach (
                slug TEXT PRIMARY KEY, email TEXT NOT NULL, source TEXT NOT NULL,
                claimed BIGINT, sent BIGINT)''')
            db('''CREATE TABLE IF NOT EXISTS nationwide_outreach_replies (
                slug TEXT PRIMARY KEY, received BIGINT NOT NULL, note TEXT NOT NULL)''')
            db('''CREATE TABLE IF NOT EXISTS nationwide_outreach_followups (
                slug TEXT PRIMARY KEY, sent BIGINT NOT NULL)''')
            db('''CREATE TABLE IF NOT EXISTS nationwide_lineup_requests (
                slug TEXT PRIMARY KEY, last_sent BIGINT, received BIGINT,
                note TEXT NOT NULL DEFAULT '', lineup_url TEXT NOT NULL DEFAULT '')''')
            db('''CREATE TABLE IF NOT EXISTS nationwide_lineup_drafts (
                slug TEXT PRIMARY KEY, reservation TEXT NOT NULL UNIQUE, reserved BIGINT NOT NULL,
                gmail_draft_id TEXT UNIQUE)''')
            db('''CREATE TABLE IF NOT EXISTS nationwide_outreach_submissions (
                slug TEXT NOT NULL, kind TEXT NOT NULL, revision TEXT NOT NULL, day TEXT NOT NULL,
                payload TEXT NOT NULL, approved INTEGER NOT NULL DEFAULT 0, PRIMARY KEY(slug,kind))''')
            db('''CREATE TABLE IF NOT EXISTS nationwide_features (
                event_slug TEXT NOT NULL, story_slug TEXT NOT NULL, story TEXT NOT NULL,
                visible INTEGER NOT NULL DEFAULT 1, pairing TEXT NOT NULL,
                PRIMARY KEY (event_slug, story_slug))''')
            db('''CREATE TABLE IF NOT EXISTS nationwide_weekly (
                week_end TEXT PRIMARY KEY, checked BIGINT NOT NULL,
                summary TEXT NOT NULL, edition TEXT NOT NULL)''')
            db('''CREATE TABLE IF NOT EXISTS nationwide_rating_weeks (
                week_end TEXT PRIMARY KEY, checked BIGINT NOT NULL,
                digest TEXT NOT NULL, changes TEXT NOT NULL)''')
            db('''CREATE TABLE IF NOT EXISTS nationwide_rating_profiles (
                ident TEXT PRIMARY KEY, next_check BIGINT NOT NULL, request TEXT NOT NULL,
                additions TEXT NOT NULL DEFAULT '')''')
            db('''CREATE INDEX IF NOT EXISTS rating_profile_due ON nationwide_rating_profiles(next_check)''')
            db('''CREATE TABLE IF NOT EXISTS nationwide_research (
                job TEXT PRIMARY KEY, checked BIGINT NOT NULL, payload TEXT NOT NULL)''')
            db('''CREATE TABLE IF NOT EXISTS nationwide_discovery_queue (
                state TEXT PRIMARY KEY, requested BIGINT NOT NULL, lease_until BIGINT NOT NULL DEFAULT 0)''')

    def research(self, job):
        with self.transaction() as db:
            row = db('SELECT checked,payload FROM nationwide_research WHERE job=?', (job,)).fetchone()
        return (row[0], json.loads(row[1])) if row else None

    def save_research(self, job, checked, payload):
        with self.transaction(write=True) as db:
            db('''INSERT INTO nationwide_research VALUES (?,?,?) ON CONFLICT(job) DO UPDATE
                SET checked=excluded.checked,payload=excluded.payload
                WHERE nationwide_research.checked<=excluded.checked''', (job, checked, json.dumps(payload)))

    def outreach_submissions(self, slug):
        with self.transaction() as db:
            return {kind: dict(json.loads(payload), revision=revision, approved=bool(approved), day=day)
                    for kind, payload, revision, approved, day in db(
                        'SELECT kind,payload,revision,approved,day FROM nationwide_outreach_submissions WHERE slug=? ORDER BY kind',
                        (slug,))}

    def save_outreach_submission(self, slug, kind, revision, day, payload):
        with self.transaction(write=True) as db:
            db('''INSERT INTO nationwide_outreach_submissions(slug,kind,revision,day,payload)
                  VALUES (?,?,?,?,?) ON CONFLICT(slug,kind) DO UPDATE SET
                  revision=excluded.revision, day=excluded.day, payload=excluded.payload, approved=0
                  WHERE nationwide_outreach_submissions.payload!=excluded.payload
                  OR nationwide_outreach_submissions.day!=excluded.day''',
               (slug, kind, revision, day, json.dumps(payload, sort_keys=True)))
            return db('SELECT revision FROM nationwide_outreach_submissions WHERE slug=? AND kind=?',
                      (slug, kind)).fetchone()[0]

    def activate_promoter_contact(self, slug, revision, today):
        with self.transaction(write=True) as db:
            lock = '' if self.sqlite else ' FOR UPDATE'
            card = db('SELECT day,payload FROM nationwide_cards WHERE slug=?' + lock, (slug,)).fetchone()
            if not card:
                return False
            day, raw = card
            if day < today or not json.loads(raw).get('calendar_visible', True):
                return False
            saved = db('''SELECT payload,approved FROM nationwide_outreach_submissions
                          WHERE slug=? AND kind='promoter' AND revision=? AND day=?''' + lock,
                       (slug, revision, day)).fetchone()
            if not saved:
                return False
            contact = json.loads(saved[0])
            if not contact['email']:
                return False
            if saved[1]:
                return bool(db('SELECT slug FROM nationwide_outreach WHERE slug=? AND email=?',
                               (slug, contact['email'])).fetchone())
            accepted = db('''INSERT INTO nationwide_outreach(slug,email,source)
                             SELECT ?,?,? WHERE NOT EXISTS (
                                 SELECT 1 FROM nationwide_lineup_drafts WHERE slug=?)
                             ON CONFLICT(slug) DO UPDATE SET email=excluded.email,source=excluded.source
                             WHERE nationwide_outreach.claimed IS NULL AND nationwide_outreach.sent IS NULL''',
                          (slug, contact['email'], 'desk:' + contact['source_url'], slug))
            if not accepted.rowcount:
                return False
            db('''UPDATE nationwide_outreach_submissions SET approved=1
                  WHERE slug=? AND kind='promoter' AND revision=?''', (slug, revision))
            return True

    def activate_saved_promoter_contacts(self, today):
        with self.transaction() as db:
            pending = db('''SELECT s.slug,s.revision FROM nationwide_outreach_submissions s
                            JOIN nationwide_cards c ON c.slug=s.slug AND c.day=s.day
                            WHERE s.kind='promoter' AND s.approved=0 AND s.day>=?''', (today,)).fetchall()
        return sum(self.activate_promoter_contact(slug, revision, today) for slug, revision in pending)

    def lineup_request(self, slug):
        with self.transaction() as db:
            return db('''SELECT last_sent, received, note, lineup_url FROM nationwide_lineup_requests
                         WHERE slug=?''', (slug,)).fetchone()

    def reserve_lineup_draft(self, slug, reservation, now, email, day):
        with self.transaction(write=True) as db:
            if not self.sqlite:
                db('SELECT slug FROM nationwide_cards WHERE slug=? FOR UPDATE', (slug,)).fetchone()
            # Keep ambiguous Gmail requests reserved so a retry cannot create another draft.
            return db('''INSERT INTO nationwide_lineup_drafts(slug,reservation,reserved)
                         SELECT c.slug,?,? FROM nationwide_cards c JOIN nationwide_outreach o ON o.slug=c.slug
                         WHERE c.slug=? AND c.day=? AND c.status!='cancelled' AND o.email=?
                           AND NOT EXISTS (SELECT 1 FROM nationwide_lineup_requests r WHERE r.slug=c.slug)
                         ON CONFLICT(slug) DO NOTHING''', (reservation, now, slug, day, email)).rowcount

    def record_lineup_draft(self, reservation, draft_id):
        with self.transaction(write=True) as db:
            return db('''UPDATE nationwide_lineup_drafts SET gmail_draft_id=? WHERE reservation=?
                         AND (gmail_draft_id IS NULL OR gmail_draft_id=?)''',
                      (draft_id, reservation, draft_id)).rowcount

    def lineup_draft(self, slug):
        with self.transaction() as db:
            return db('SELECT gmail_draft_id FROM nationwide_lineup_drafts WHERE slug=?', (slug,)).fetchone()

    def mark_lineup_request_sent(self, slug, now):
        with self.transaction(write=True) as db:
            return db('''INSERT INTO nationwide_lineup_requests(slug,last_sent) VALUES (?,?)
                         ON CONFLICT(slug) DO UPDATE SET last_sent=excluded.last_sent
                         WHERE nationwide_lineup_requests.received IS NULL
                         AND (nationwide_lineup_requests.last_sent IS NULL
                              OR nationwide_lineup_requests.last_sent<=?)''',
                      (slug, now, now - OUTREACH_FOLLOW_UP_SECONDS)).rowcount

    def record_lineup_reply(self, slug, now, note, lineup_url):
        with self.transaction(write=True) as db:
            db('''INSERT INTO nationwide_lineup_requests(slug,received,note,lineup_url) VALUES (?,?,?,?)
                  ON CONFLICT(slug) DO UPDATE SET received=COALESCE(nationwide_lineup_requests.received,excluded.received),
                       note=excluded.note,lineup_url=excluded.lineup_url''', (slug, now, note, lineup_url))

    def outreach(self):
        with self.transaction() as db:
            return db('''SELECT nationwide_outreach.slug, email, source, payload
                FROM nationwide_outreach JOIN nationwide_cards USING (slug)
                WHERE sent IS NULL AND claimed IS NULL ORDER BY day, slug''').fetchall()

    def outreach_history(self):
        with self.transaction() as db:
            return db('''SELECT o.slug, o.email, o.source, c.payload, o.claimed, o.sent, r.received, r.note
                FROM nationwide_outreach o JOIN nationwide_cards c ON o.slug=c.slug
                LEFT JOIN nationwide_outreach_replies r ON o.slug=r.slug
                WHERE o.claimed IS NOT NULL ORDER BY COALESCE(o.sent,o.claimed) DESC, o.slug''').fetchall()

    def outreach_records(self, slug=None):
        query = '''SELECT o.slug, o.email, c.payload, o.claimed, o.sent, r.received, r.note, f.sent
            FROM nationwide_outreach o JOIN nationwide_cards c ON o.slug=c.slug
            LEFT JOIN nationwide_outreach_replies r ON o.slug=r.slug
            LEFT JOIN nationwide_outreach_followups f ON o.slug=f.slug'''
        with self.transaction() as db:
            return db(query + (' WHERE o.slug=?' if slug else ''), (slug,) if slug else ()).fetchall()

    def pending_notice(self, slug):
        with self.transaction() as db:
            row = db('''SELECT o.email, o.source, c.payload FROM nationwide_outreach o
                JOIN nationwide_cards c ON o.slug=c.slug
                WHERE o.slug=? AND o.claimed IS NOT NULL AND o.sent IS NULL''', (slug,)).fetchone()
        if row:
            email, source, payload = row
            card = json.loads(payload)
            today = datetime.now(ZoneInfo('America/Los_Angeles')).date().isoformat()
            if card.get('calendar_visible', True) and card['date'] >= today:
                return email, source, card['name']
        return None

    def mark_replied(self, slug, now, note):
        with self.transaction(write=True) as db:
            return db('''INSERT INTO nationwide_outreach_replies (slug, received, note)
                SELECT slug, ?, ? FROM nationwide_outreach WHERE slug=? AND sent IS NOT NULL
                ON CONFLICT(slug) DO UPDATE SET note=excluded.note''', (now, note, slug)).rowcount

    def claim_outreach(self, slug, now):
        with self.transaction(write=True) as db:
            lock = '' if self.sqlite else ' FOR UPDATE'
            row = db('SELECT payload FROM nationwide_cards WHERE slug=?' + lock, (slug,)).fetchone()
            if not row:
                return None
            card = json.loads(row[0])
            today = datetime.fromtimestamp(now, ZoneInfo('America/Los_Angeles')).date().isoformat()
            if not card.get('calendar_visible', True) or card['date'] < today:
                return None
            recipient = db('''UPDATE nationwide_outreach SET claimed=? WHERE slug=?
                AND claimed IS NULL AND sent IS NULL
                RETURNING email, source''', (now, slug)).fetchone()
            return (*recipient, card['name']) if recipient else None

    def mark_sent(self, slug, now):
        with self.transaction(write=True) as db:
            return db('UPDATE nationwide_outreach SET sent=? WHERE slug=? AND claimed IS NOT NULL AND sent IS NULL',
                      (now, slug)).rowcount

    def mark_followed_up(self, slug, now):
        due = now - OUTREACH_FOLLOW_UP_SECONDS
        with self.transaction(write=True) as db:
            return db('''INSERT INTO nationwide_outreach_followups (slug, sent)
                SELECT o.slug, ? FROM nationwide_outreach o
                LEFT JOIN nationwide_outreach_replies r ON o.slug=r.slug
                WHERE o.slug=? AND o.sent<=? AND r.slug IS NULL
                ON CONFLICT(slug) DO UPDATE SET sent=excluded.sent
                WHERE nationwide_outreach_followups.sent<=?''',
                      (now, slug, due, due)).rowcount

    @staticmethod
    def record_lineup_check(db, slug, fingerprint, now, status):
        # A retry must not advance the last successful check, including when
        # article generation ran independently of the lineup check.
        db('''INSERT INTO nationwide_lineup_checks VALUES (?,?,?,?,?)
              ON CONFLICT(slug) DO UPDATE SET fingerprint=excluded.fingerprint,
                attempted=excluded.attempted, status=excluded.status,
                succeeded=CASE WHEN nationwide_lineup_checks.fingerprint=excluded.fingerprint
                    THEN COALESCE(excluded.succeeded,nationwide_lineup_checks.succeeded)
                    ELSE excluded.succeeded END
              WHERE nationwide_lineup_checks.attempted<=excluded.attempted''',
           (slug, fingerprint, now, None if status == 'failed' else now, status))

    def lineup_checks(self, *, state=None, slug=None):
        """Only checks for the current card revision. Never use a calendar scan as a lineup check."""
        column, value = ('c.slug', slug) if slug else ('c.state', state)
        with self.transaction() as db:
            rows = db(f'''SELECT c.slug,l.attempted,l.succeeded,l.status FROM nationwide_cards c
                        JOIN nationwide_lineup_checks l ON l.slug=c.slug AND l.fingerprint=c.fingerprint
                        WHERE {column}=?''', (value,)).fetchall()
        def local_day(stamp):
            return datetime.fromtimestamp(stamp, ZoneInfo('America/Los_Angeles')).date().isoformat() if stamp else None
        return {key: dict(checked=local_day(succeeded), failed=local_day(attempted) if status == 'failed' else None,
                          status=status) for key, attempted, succeeded, status in rows}

    def lineup(self, slug):
        with self.transaction() as db:
            if slug == FURY_128:
                rows = db('''SELECT slug,lineup,state,sport FROM nationwide_lineups JOIN nationwide_cards USING (slug)
                    WHERE slug IN (?,?) AND state='tx' AND sport='mma' AND day='2027-01-24'
                    AND nationwide_lineups.fingerprint=nationwide_cards.fingerprint''',
                          (slug, FURY_128_AMATEUR)).fetchall()
                if len(rows) == 2:
                    return _join_saved_divisions({k: verified_lineup(raw, st, sport)
                                                  for k, raw, st, sport in rows}).get(slug)
            row = db('''SELECT lineup,state,sport FROM nationwide_lineups JOIN nationwide_cards USING (slug)
                WHERE slug=? AND nationwide_lineups.fingerprint=nationwide_cards.fingerprint''', (slug,)).fetchone()
        return verified_lineup(*row) if row else None

    def lineups(self):
        with self.transaction() as db:
            rows = db('''SELECT slug,lineup,state,sport,day
                FROM nationwide_lineups JOIN nationwide_cards USING (slug)
                WHERE nationwide_lineups.fingerprint=nationwide_cards.fingerprint''').fetchall()
            result = {slug: verified_lineup(lineup, state, sport) for slug, lineup, state, sport, day in rows}
            if sum(1 for slug, _, state, sport, day in rows if slug in (FURY_128, FURY_128_AMATEUR)
                   and (state, sport, day) == ('tx', 'mma', '2027-01-24')) == 2:
                _join_saved_divisions(result)
            return result

    def scans(self):
        with self.transaction() as db:
            return db('SELECT source, checked, status, count FROM nationwide_scans ORDER BY source').fetchall()

    def cards(self, state=None):
        sql = 'SELECT slug, sport, payload FROM nationwide_cards'
        with self.transaction() as db:
            rows = db(sql + ' WHERE state=?', (state,)) if state else db(sql)
            return {slug: (sport, json.loads(payload)) for slug, sport, payload in rows}

    def card(self, slug):
        with self.transaction() as db:
            row = db('SELECT sport, payload FROM nationwide_cards WHERE slug=?', (slug,)).fetchone()
        return (row[0], json.loads(row[1])) if row else None

    def articles(self, slug=None):
        sql = 'SELECT slug, story FROM nationwide_cards WHERE story IS NOT NULL'
        with self.transaction() as db:
            rows = db(sql + ' AND slug=?', (slug,)) if slug else db(sql)
            articles = {
                key: {'regional-card-preview': worker_article(key, 'regional-card-preview', story)}
                for key, story in rows
            }
            features = 'SELECT event_slug, story_slug, story FROM nationwide_features WHERE visible=1'
            rows = db(features + ' AND event_slug=?', (slug,)) if slug else db(features)
            for event_slug, story_slug, story in rows:
                articles.setdefault(event_slug, {})[story_slug] = worker_article(event_slug, story_slug, story)
            return articles

    def pending(self, today):
        with self.transaction() as db:
            return [row[0] for row in db("""SELECT slug FROM nationwide_cards
                WHERE day>=? AND status IN ('queued','waiting-briefs','ready','retry','processing')
                ORDER BY day, slug""", (today.isoformat(),))]

    def research_snapshot(self, event, state, sport, end, starts_after, local_slugs):
        """Read eligible cards and their matching lineup revisions without loading any article text."""
        if event:
            condition, params = 'c.slug=?', [event]
        else:
            condition, params = 'c.day<=?', [end]
            for clause, value in [('c.state=?', state), ('c.sport=?', sport), ('c.day>?', starts_after)]:
                if value:
                    condition += ' AND ' + clause
                    params.append(value)
            # A rescheduled / cancelled shared card must still supersede an older local listing.
            if local_slugs:
                condition += ' OR c.slug IN (SELECT value FROM json_each(?))' if self.sqlite else ' OR c.slug=ANY(?::text[])'
                params.append(json.dumps(list(local_slugs)) if self.sqlite else list(local_slugs))
        with self.transaction() as db:
            rows = db(f'''SELECT c.slug, c.state, c.sport, c.payload, l.lineup,
                    c.story IS NOT NULL OR c.status='covered' OR EXISTS(
                        SELECT 1 FROM nationwide_features f WHERE f.event_slug=c.slug AND f.visible=1
                            AND f.story_slug!='event-guide')
                FROM nationwide_cards c LEFT JOIN nationwide_lineups l
                ON c.slug=l.slug AND c.fingerprint=l.fingerprint WHERE {condition}''', params).fetchall()
        cards = {slug: (category, json.loads(payload)) for slug, _, category, payload, _, _ in rows}
        lineups = {slug: verified_lineup(lineup, code, category)
                   for slug, code, category, _, lineup, _ in rows if lineup is not None}
        return cards, lineups, {slug for slug, *_, covered in rows if covered}
