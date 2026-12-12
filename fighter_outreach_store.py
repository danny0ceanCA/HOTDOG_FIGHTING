"""Private, per-matchup fighter outreach records."""

from nationwide_store import NationwideStore


class FighterOutreachStore:
    def __init__(self, database, *, sqlite):
        self.storage = NationwideStore(database, sqlite=sqlite)
        with self.storage.transaction(write=True) as db:
            if not sqlite:
                db('SELECT pg_advisory_xact_lock(172840912)')
            db('''CREATE TABLE IF NOT EXISTS desk_fighter_outreach (
                slug TEXT NOT NULL, matchup TEXT NOT NULL, channel TEXT NOT NULL, destination TEXT NOT NULL,
                stage TEXT NOT NULL, notes TEXT NOT NULL, questions TEXT NOT NULL, answers TEXT NOT NULL,
                editor TEXT NOT NULL, updated TEXT NOT NULL,
                revision INTEGER NOT NULL, PRIMARY KEY (slug, matchup))''')

    def summaries(self):
        with self.storage.transaction() as db:
            return {(slug, matchup): (stage, has_reply) for slug, matchup, stage, has_reply in
                    db("SELECT slug, matchup, stage, trim(answers)<>'' FROM desk_fighter_outreach").fetchall()}

    def get(self, slug, matchup):
        fields = ('channel', 'destination', 'stage', 'notes', 'questions', 'answers', 'editor', 'updated', 'revision')
        with self.storage.transaction() as db:
            row = db('''SELECT channel, destination, stage, notes, questions, answers, editor, updated, revision
                        FROM desk_fighter_outreach WHERE slug=? AND matchup=?''', (slug, matchup)).fetchone()
        return dict(zip(fields, row, strict=True)) if row else dict(
            channel='instagram', destination='', stage='new', notes='', questions='', answers='',
            editor='', updated='', revision=0)

    def save(self, slug, matchup, record, editor, updated, revision):
        fields = ('channel', 'destination', 'stage', 'notes', 'questions', 'answers')
        with self.storage.transaction(write=True) as db:
            return db('''INSERT INTO desk_fighter_outreach
                (slug, matchup, channel, destination, stage, notes, questions, answers, editor, updated, revision)
                VALUES (?,?,?,?,?,?,?,?,?,?,1) ON CONFLICT (slug, matchup) DO UPDATE SET
                channel=excluded.channel, destination=excluded.destination, stage=excluded.stage,
                notes=excluded.notes, questions=excluded.questions, answers=excluded.answers,
                editor=excluded.editor, updated=excluded.updated,
                revision=desk_fighter_outreach.revision+1
                WHERE desk_fighter_outreach.revision=?''',
                (slug, matchup, *(record[name] for name in fields), editor, updated, revision)).rowcount == 1
