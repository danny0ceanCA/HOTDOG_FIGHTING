"""Distribution of the weekly edition through the shared nationwide database."""
from datetime import date, datetime, time, timedelta
from hashlib import sha256
import json
import logging
from pathlib import Path

from amateur_events import PACIFIC
from finish_feeds import feed_sheets
from competition import rate_week
from finish_evidence import enrich_sheets
from monday_finish import PUBLIC_SPORT, competition_edition, is_bare_knuckle, results_for_week
from nationwide_store import new_staff_byline
from rating_research import apply_records, enroll_profiles, profile_updates, refresh_one, research_one
from rating_store import prior_history, save_changes


log = logging.getLogger(__name__)
FIRST_WEEK = date(2026, 12, 13)


def save_result_sheet(db, slug, fingerprint, now, sheet, *, invalidated=()):
    """Commit evidence only while the worker still owns this version of the card."""
    if not sheet['complete']:
        previous = db('SELECT payload FROM nationwide_research WHERE job=?', ('finish:' + slug,)).fetchone()
        if previous:
            saved = json.loads(previous[0])
            old = saved['sheet']
            # An alternate source must not downgrade better evidence during an outage.
            if (saved['fingerprint'] == fingerprint and old['url'] != sheet['url']
                    and old['url'] not in invalidated
                    and (old['complete'] or len(old['bouts']) >= len(sheet['bouts']))):
                return
    db('''INSERT INTO nationwide_research(job, checked, payload) VALUES (?,?,?)
          ON CONFLICT(job) DO UPDATE SET checked=excluded.checked,payload=excluded.payload
          WHERE nationwide_research.checked<=excluded.checked''',
       ('finish:' + slug, now, json.dumps(dict(sheet=sheet, fingerprint=fingerprint))))


def invalidate_result_sheet(db, slug, fingerprint, now, invalidated):
    """Only a fresh, matched correction can withdraw a previously verified sheet."""
    job = 'finish:' + slug
    row = db('SELECT payload FROM nationwide_research WHERE job=? AND checked<=?', (job, now)).fetchone()
    if row:
        saved = json.loads(row[0])
        if saved['fingerprint'] == fingerprint and saved['sheet']['url'] in invalidated:
            db('DELETE FROM nationwide_research WHERE job=? AND payload=? AND checked<=?', (job, row[0], now))


def load_sheets(db, end):
    start = (end - timedelta(days=6)).isoformat()
    sheets = list(feed_sheets(db, start, end.isoformat()))
    rows = db("""SELECT c.slug,c.payload,c.fingerprint,r.payload FROM nationwide_cards c
                 JOIN nationwide_research r ON r.job='finish:' || c.slug
                 WHERE c.day BETWEEN ? AND ? AND c.status!='cancelled' ORDER BY c.slug""",
              (start, end.isoformat()))
    for slug, raw_card, fingerprint, raw in rows:
        saved, card = json.loads(raw), json.loads(raw_card)
        sheet = saved['sheet']
        if (saved['fingerprint'] == fingerprint and sheet['slug'] == slug and sheet['date'] == card['date']
                and sheet['state'] == card['state'] and card.get('calendar_visible', True)
                and not card.get('duplicate_of') and not is_bare_knuckle(card)):
            sheets.append(sheet)
    return sheets


def publication_time(end):
    return datetime.combine(end + timedelta(days=1), time(9), tzinfo=PACIFIC)


def completed_week(instant):
    local = instant.astimezone(PACIFIC)
    end = local.date() - timedelta(days=local.weekday() + 1)
    if local < publication_time(end):
        end -= timedelta(days=7)
    return end


def results_start(instant):
    """Keep every day of the open issue eligible for late reports until the next cutoff."""
    return completed_week(instant) - timedelta(days=6)


def queue_open_results(store, instant):
    """Revisit the open week once after upgrading the result readers."""
    end = completed_week(instant)
    if end <= FIRST_WEEK:
        return 0
    now = int(instant.timestamp())
    with store.transaction(write=True) as db:
        marker = db("""INSERT INTO nationwide_research(job,checked,payload) VALUES (?,?,?)
                       ON CONFLICT(job) DO NOTHING""", ('finish-recheck:partial-mma-v1', now, '{}'))
        if not marker.rowcount:
            return 0
        return db("""UPDATE nationwide_cards SET next_check=0
                     WHERE sport='mma' AND day BETWEEN ? AND ? AND status!='cancelled'
                       AND (lease_until IS NULL OR lease_until<=?)""",
                  (results_start(instant).isoformat(), end.isoformat(), now)).rowcount


def _launch():
    return json.loads(Path(__file__).with_name('monday_2026_12_13.json').read_text(encoding='utf-8'))


def launch_cards(launch):
    """Run the reviewed opening week through the same rules as subsequent weeks."""
    histories = json.loads(Path(__file__).with_name('history_2026_12_13.json').read_text(encoding='utf-8'))
    cards = list(results_for_week(launch['cards'], FIRST_WEEK))
    for card in cards:
        for bout in card['bouts']:
            for side in ('winner', 'loser'):
                data = histories.get(bout.get(side + '_id'))
                if data and data['name'] == bout[side]:
                    bout[side + '_evidence'] = data
                    if data.get('path'):
                        bout[side + '_path'] = data['path']
    return cards


def _matched_cards(db, end):
    sheets = enrich_sheets(db, load_sheets(db, end))
    return list(results_for_week(sheets, end))


def _competition_cards(db, end):
    return apply_records(db, _matched_cards(db, end))


def check_fighter_history(store, instant):
    """Check one public profile for an open week, outside all DB transactions."""
    end = completed_week(instant)
    yesterday = instant.astimezone(PACIFIC).date() - timedelta(days=1)
    cards = []
    with store.transaction() as db:
        for sunday in (end, end + timedelta(days=7), end + timedelta(days=14)):
            if sunday > FIRST_WEEK and sunday - timedelta(days=6) <= yesterday:
                # Keep the original classification as the cache key even when
                # a previous attempt found a level but no usable record.
                cards.extend(c for c in _matched_cards(db, sunday) if c['date'] <= yesterday.isoformat())
    now = int(instant.timestamp())
    if cards and research_one(store, cards, now):
        return True
    return refresh_one(store, now, (end + timedelta(days=1)).isoformat())


def publish_week(store, instant):
    """Replace a week's article and rating changes together, always from the prior Sunday."""
    end = completed_week(instant)
    if end < FIRST_WEEK:
        return False
    key = end.isoformat()
    now = int(instant.timestamp())
    with store.transaction() as db:
        previous = db('SELECT checked FROM nationwide_weekly WHERE week_end=?', (key,)).fetchone()
        if previous and previous[0] >= now:
            return False
        revision = db('SELECT checked,digest FROM nationwide_rating_weeks WHERE week_end=?', (key,)).fetchone()
        if revision and revision[0] >= now:
            return False
        copy = None
        if end == FIRST_WEEK:
            launch = _launch()
            cards = launch_cards(launch)
            copy = launch.get("copy")
        else:
            cards = _competition_cards(db, end)
        if not cards and not previous and not revision:
            return False
        updates = profile_updates(db, key) if end > FIRST_WEEK else {}
        digest = sha256(json.dumps([PUBLIC_SPORT, cards, copy, updates], sort_keys=True).encode()).hexdigest()
        if revision and revision[1] == digest:
            return False
        history = prior_history(db, key)
    rated, changes = rate_week(cards, history, updates)
    issue = competition_edition(rated, end, copy)
    if issue:
        # Boxing corrections should update private histories without touching
        # the article timestamp or making the Spotlight look newly published.
        article_digest = sha256(json.dumps(issue, sort_keys=True).encode()).hexdigest()
    with store.transaction(write=True) as db:
        # Two worker processes can overlap during a deployment. Do not let
        # the older calculation overwrite a correction or add its fights twice.
        if not save_changes(db, key, now, digest, changes):
            return False
        enroll_profiles(db, changes['fighters'], now)
        # Read the original publication credit after acquiring this week's write lock.
        existing = db('SELECT summary FROM nationwide_weekly WHERE week_end=?', (key,)).fetchone()
        last = json.loads(existing[0]) if existing else {}
        if issue and last.get('digest') == article_digest:
            return False
        if not issue:
            if not last.get('rows'):
                # Even a one-bout card is part of the fighter's career.
                return False
            hidden = dict(published_at=last['published_at'], staff_pen_name=last.get('staff_pen_name'), rows=[], digest=digest)
            db("""UPDATE nationwide_weekly SET checked=?,summary=?,edition=''
                  WHERE week_end=?""", (now, json.dumps(hidden), key))
            log.info('Withdrew The Monday Finish for %s after results changed', key)
            return True
        issue['published_at'] = last.get('published_at', instant.isoformat())
        issue['updated_at'] = instant.isoformat()
        issue['staff_pen_name'] = last.get('staff_pen_name') or issue.get('staff_pen_name') or new_staff_byline()
        summary = {k: issue[k] for k in ('sport', 'start', 'end', 'headline', 'total', 'finishes', 'states',
                                         'published_at', 'staff_pen_name')}
        summary.update(digest=article_digest, provisional=issue.get('provisional', False),
                       rows=[dict(code=r['code'], rank=r['rank']) for r in issue['rows']])
        db("""INSERT INTO nationwide_weekly(week_end,checked,summary,edition) VALUES (?,?,?,?)
              ON CONFLICT(week_end) DO UPDATE SET checked=excluded.checked,summary=excluded.summary,
              edition=excluded.edition""", (key, now, json.dumps(summary), json.dumps(issue)))
    log.info('Published The Monday Finish for %s, %d states ranked', key, len(issue['rows']))
    return True


def latest_week(store):
    with store.transaction() as db:
        return next(_published(db), None)


def published_weeks(store):
    """Read the public MMA summaries without loading the full fight reports."""
    with store.transaction() as db:
        return list(_published(db))


def _published(db):
    # Keep earlier mixed-sport results out of MMA season points and movement.
    for raw, in db("SELECT summary FROM nationwide_weekly WHERE edition<>'' ORDER BY week_end DESC"):
        summary = json.loads(raw)
        if summary.get('sport') == PUBLIC_SPORT:
            yield summary


def week_and_archive(store, key):
    with store.transaction() as db:
        row = db("SELECT edition FROM nationwide_weekly WHERE week_end=? AND edition<>''", (key,)).fetchone()
        if not row:
            return None, []
        issue = json.loads(row[0])
        if issue.get('sport') != PUBLIC_SPORT:
            return None, []
        archive = list(_published(db))
        issue['has_ratings'] = bool(db("SELECT 1 FROM nationwide_rating_weeks WHERE week_end=? AND changes<>''",
                                       (key,)).fetchone())
    return issue, archive
