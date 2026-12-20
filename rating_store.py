"""One atomic set of changes per Sunday. Earlier snapshots never see future bouts."""
from collections import defaultdict
import json

from opposition import qualified


def prior_history(db, week):
    history = dict(fighters={}, promoters={})
    for raw, in db("SELECT changes FROM nationwide_rating_weeks WHERE changes<>'' AND week_end<? ORDER BY week_end",
                   (week,)):
        rows = json.loads(raw)
        for kind in history:
            history[kind].update(rows[kind])
    return history


def save_changes(db, week, now, digest, changes):
    # A revision replaces the whole week's contribution, including removals.
    return db('''INSERT INTO nationwide_rating_weeks(week_end,checked,digest,changes) VALUES(?,?,?,?)
                 ON CONFLICT(week_end) DO UPDATE SET checked=excluded.checked,digest=excluded.digest,
                 changes=excluded.changes WHERE nationwide_rating_weeks.checked < excluded.checked''',
              (week, now, digest, json.dumps(changes, separators=(',', ':')) if changes['fighters'] else '')).rowcount


def _board(previous, updates, kind):
    fighters = kind == 'fighters'
    metric = 'rating' if fighters else 'score'
    groups = defaultdict(list)
    for ident, item in (previous | updates).items():
        old = previous.get(ident)
        group = (item['sport'], item['level'], item.get('division')) if fighters else ('promoters',)
        provisional = not qualified(item) if fighters else item['cards'] < 3
        value = round(item[metric], 2)
        row = dict(item, rank=None, provisional=provisional,
                   change=round(value - round(old[metric], 2), 2) if old else 0.)
        row[metric] = value
        groups[group].append(row)
    for rows in groups.values():
        rows.sort(key=lambda r: (r['provisional'], -r[metric], r['name'].casefold()))
        last, rank = None, None
        for position, row in enumerate(rows, 1):
            if not row['provisional']:
                if last != row[metric]:
                    rank, last = position, row[metric]
                row['rank'] = rank
            yield row


def _alumni(fighters, promoters):
    """Count distinct participants per promotion, as of the selected Sunday."""
    by_promotion = {key: (set(), set()) for key in promoters}
    for ident, person in fighters.items():
        if person['level'] == 'unknown':
            continue
        for fight in person.get('history', []):
            tag = fight.get('promoter')
            if tag not in by_promotion:
                continue
            all_fighters, later_ranked = by_promotion[tag]
            all_fighters.add(ident)
            if (qualified(person) and fight['date'] < person['last_seen']
                    and sum(b['date'] <= fight['date'] for b in person['history']) < 3):
                later_ranked.add(ident)
    for tag, item in promoters.items():
        people, ranked = by_promotion[tag]
        item.update(alumni=len(people), ranked_alumni=len(ranked),
                    confidence='High' if item['cards'] >= 6 else 'Medium' if item['cards'] >= 3 else 'Low')


def public_snapshot(store, week=None):
    with store.transaction() as db:
        weeks = [day for day, in db(
            "SELECT week_end FROM nationwide_rating_weeks WHERE changes<>'' ORDER BY week_end DESC")]
        if not weeks or (week and week not in weeks):
            return None, weeks
        end = week or weeks[0]
        raw = db("SELECT changes FROM nationwide_rating_weeks WHERE week_end=?", (end,)).fetchone()
        if not raw or not raw[0]:
            return None, weeks
        changes = json.loads(raw[0])
        history = prior_history(db, end)
        issue = db("SELECT 1 FROM nationwide_weekly WHERE week_end=? AND edition<>''", (end,)).fetchone()
    snapshot = dict(end=end, has_issue=bool(issue))
    _alumni(history['fighters'] | changes['fighters'], history['promoters'] | changes['promoters'])
    for kind in history:
        snapshot[kind] = list(_board(history[kind], changes[kind], kind))
    return snapshot, weeks
