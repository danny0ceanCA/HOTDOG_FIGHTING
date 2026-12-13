"""Short, exclusive assignments for API researchers. All mutations share the brief transaction."""

from datetime import datetime, timezone
from secrets import token_urlsafe
from time import time


CLAIM_SECONDS = 2 * 60 * 60


def initialize_assignments(conn):
    conn.execute('''CREATE TABLE IF NOT EXISTS fighter_brief_assignments (
        event_slug TEXT NOT NULL, fighter TEXT NOT NULL, opponent TEXT NOT NULL,
        contributor TEXT NOT NULL, claim_id TEXT NOT NULL, expires_at BIGINT NOT NULL,
        status TEXT NOT NULL, submitted_at BIGINT,
        PRIMARY KEY (event_slug, fighter, opponent)
    )''')
    conn.execute('''CREATE INDEX IF NOT EXISTS fighter_brief_expiry
        ON fighter_brief_assignments (expires_at) WHERE submitted_at IS NULL''')


class BriefAssignments:
    def __init__(self, conn, *, postgres=False):
        self.conn = conn
        self.postgres = postgres
        self.now = int(time())

    def execute(self, sql, params=()):
        return self.conn.execute(sql.replace('?', '%s') if self.postgres else sql, params)

    def claim(self, cards, contributor, limit, saved):
        self.execute('DELETE FROM fighter_brief_assignments WHERE submitted_at IS NULL AND expires_at<=?',
                     (self.now,))
        reserved = {(slug, fighter, opponent): (owner, claim_id, expiry, status)
                    for slug, fighter, opponent, owner, claim_id, expiry, status in self.execute(
                        '''SELECT event_slug, fighter, opponent, contributor, claim_id, expires_at, status
                           FROM fighter_brief_assignments WHERE submitted_at IS NULL ORDER BY expires_at''')}
        # Resume before handing out new work, even if a new, earlier card just appeared.
        available = None
        for card in cards:
            slug = card['event']
            pending = []
            resume = []
            active_id = None
            for row in card['fighters']:
                key = (slug, row['fighter'], row['opponent'])
                if key in saved:
                    continue
                if key not in reserved:
                    pending.append(row)
                    continue
                owner, claim_id, expiry, status = reserved[key]
                if owner == contributor and status == 'claimed' and active_id in (None, claim_id):
                    active_id, expires = claim_id, expiry
                    resume.append(row)
            if resume:
                return self.assignment(card, resume, active_id, expires)
            if pending and available is None:
                available = card, pending[:limit]
        if not available:
            return None
        card, fighters = available
        claim_id, expires = token_urlsafe(24), self.now + CLAIM_SECONDS
        for row in fighters:
            self.execute('''INSERT INTO fighter_brief_assignments
                (event_slug, fighter, opponent, contributor, claim_id, expires_at, status)
                VALUES (?, ?, ?, ?, ?, ?, 'claimed')
                ON CONFLICT (event_slug, fighter, opponent) DO UPDATE SET
                contributor=excluded.contributor, claim_id=excluded.claim_id, expires_at=excluded.expires_at,
                status='claimed', submitted_at=NULL''',
                (card['event'], row['fighter'], row['opponent'], contributor, claim_id, expires))
        return self.assignment(card, fighters, claim_id, expires)

    @staticmethod
    def assignment(card, fighters, claim_id, expires):
        return dict(card, fighters=fighters, claim_id=claim_id,
                    expires_at=datetime.fromtimestamp(expires, timezone.utc).isoformat())

    def release(self, contributor, claim_id, defer_hours):
        return self.execute('''UPDATE fighter_brief_assignments SET status='deferred', expires_at=?
            WHERE contributor=? AND claim_id=? AND status='claimed' AND expires_at>?''',
            (self.now + defer_hours * 3600, contributor, claim_id, self.now)).rowcount

    def permitted(self, slug, updates, contributor, claim_id):
        active = {(fighter, opponent): (owner, token) for fighter, opponent, owner, token in self.execute(
            """SELECT fighter, opponent, contributor, claim_id FROM fighter_brief_assignments
               WHERE event_slug=? AND status='claimed' AND expires_at>?""", (slug, self.now))}
        pending = {}
        for name, brief in updates.items():
            lease = active.get((name, brief.opponent))
            if claim_id:
                allowed = lease == (contributor, claim_id)
            else:
                # Legacy clients may submit unclaimed work or finish their own assignment.
                allowed = not lease or lease[0] == contributor
            if allowed:
                pending[name] = brief
        return pending

    def record(self, slug, saved, updates, contributor, claim_id):
        for name in saved:
            self.execute('''INSERT INTO fighter_brief_assignments
                (event_slug, fighter, opponent, contributor, claim_id, expires_at, status, submitted_at)
                VALUES (?, ?, ?, ?, ?, 0, 'submitted', ?)
                ON CONFLICT (event_slug, fighter, opponent) DO UPDATE SET contributor=excluded.contributor,
                claim_id=excluded.claim_id, expires_at=0, status='submitted', submitted_at=excluded.submitted_at''',
                (slug, name, updates[name].opponent, contributor, claim_id or '', self.now))
        if saved and self.postgres and self.execute("SELECT to_regclass('nationwide_cards')").fetchone()[0]:
            # Wait for an in-flight worker changing 'processing' to 'waiting-briefs'.
            # A conditional UPDATE alone can miss that uncommitted transition.
            self.execute('SELECT slug FROM nationwide_cards WHERE slug=? FOR UPDATE', (slug,))
            self.execute("""UPDATE nationwide_cards SET next_check=? WHERE slug=? AND status='waiting-briefs'
                           AND next_check>?""", (self.now, slug, self.now))

    def totals(self):
        rows = self.execute("""SELECT contributor,
            SUM(CASE WHEN status='claimed' THEN 1 ELSE 0 END),
            SUM(CASE WHEN status='deferred' THEN 1 ELSE 0 END),
            SUM(CASE WHEN status='submitted' THEN 1 ELSE 0 END)
            FROM fighter_brief_assignments WHERE submitted_at IS NOT NULL OR expires_at>?
            GROUP BY contributor ORDER BY contributor""", (self.now,))
        return [dict(contributor=name, active=active, deferred=deferred, submitted=submitted)
                for name, active, deferred, submitted in rows]
