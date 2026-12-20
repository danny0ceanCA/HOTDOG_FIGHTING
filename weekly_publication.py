"""Distribution of the weekly edition through the shared nationwide database."""
from datetime import date, timedelta
from hashlib import sha256
import json
import logging
from pathlib import Path

from amateur_events import PACIFIC
from finish_feeds import feed_sheets, source_checks
from monday_finish import edition, is_bare_knuckle


log = logging.getLogger(__name__)
FIRST_WEEK = date(2026, 12, 13)


def save_result_sheet(db, slug, fingerprint, now, sheet):
    """Commit evidence only while the worker still owns this version of the card."""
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


def completed_week(instant):
    local = instant.astimezone(PACIFIC)
    end = local.date() - timedelta(days=local.weekday() + 1)
    if local.weekday() == 0 and local.hour < 9:
        end -= timedelta(days=7)
    return end


def results_start(instant):
    """Keep every day of the open issue eligible for late reports until the next cutoff."""
    return completed_week(instant) - timedelta(days=6)


def publish_week(store, instant):
    """Run on the first poll after Monday at nine Pacific. Reconcile late results in place."""
    end = completed_week(instant)
    if end < FIRST_WEEK:
        return False
    key = end.isoformat()
    now = int(instant.timestamp())
    with store.transaction() as db:
        previous = db('SELECT checked,summary FROM nationwide_weekly WHERE week_end=?', (key,)).fetchone()
        if previous and (end == FIRST_WEEK or previous[0] >= now):
            return False
        sheets = load_sheets(db, end) if end != FIRST_WEEK else None
    copy = None
    if end == FIRST_WEEK:
        # Commission sheets and promoter reports verified for the inaugural issue.
        launch = json.loads(Path(__file__).with_name('monday_2026_12_13.json').read_text(encoding='utf-8'))
        sheets, copy = launch['cards'], launch['copy']
    if not sheets and not previous:
        return False
    digest = sha256(json.dumps(sheets, sort_keys=True).encode()).hexdigest()
    last = json.loads(previous[1]) if previous else {}
    if last.get('digest') == digest:
        return False
    issue = edition(sheets, end, copy)
    if not issue:
        if not previous or not last.get('rows'):
            return False
        # A retraction can remove the final qualifying state. Keep the original
        # publication time and version guard in case a corrected sheet follows.
        hidden = dict(published_at=last['published_at'], rows=[], digest=digest)
        with store.transaction(write=True) as db:
            result = db("""UPDATE nationwide_weekly SET checked=?,summary=?,edition=''
                           WHERE week_end=? AND checked=?""", (now, json.dumps(hidden), key, previous[0]))
        if result.rowcount:
            log.info('Withdrew The Monday Finish for %s after results changed', key)
        return bool(result.rowcount)
    issue['published_at'] = last.get('published_at', instant.isoformat())
    issue['updated_at'] = instant.isoformat()
    summary = {k: issue[k] for k in ('start', 'end', 'headline', 'total', 'finishes', 'states', 'published_at')}
    summary.update(digest=digest, rows=[dict(code=r['code'], rank=r['rank']) for r in issue['rows']])
    with store.transaction(write=True) as db:
        # A concurrent publisher may already have installed a newer copy of this issue.
        if previous:
            result = db('''UPDATE nationwide_weekly SET checked=?,summary=?,edition=?
                           WHERE week_end=? AND checked=?''',
                        (now, json.dumps(summary), json.dumps(issue), key, previous[0]))
        else:
            result = db('''INSERT INTO nationwide_weekly(week_end,checked,summary,edition) VALUES (?,?,?,?)
                           ON CONFLICT(week_end) DO NOTHING''', (key, now, json.dumps(summary), json.dumps(issue)))
    if result.rowcount:
        log.info('Published The Monday Finish for %s, %d states ranked', key, len(issue['rows']))
    return bool(result.rowcount)


def latest_week(store):
    with store.transaction() as db:
        row = db("SELECT summary FROM nationwide_weekly WHERE edition<>'' ORDER BY week_end DESC LIMIT 1").fetchone()
    return json.loads(row[0]) if row else None


def week_and_archive(store, key):
    with store.transaction() as db:
        row = db("SELECT edition FROM nationwide_weekly WHERE week_end=? AND edition<>''", (key,)).fetchone()
        if not row:
            return None, []
        archive = [json.loads(raw) for raw, in db(
            "SELECT summary FROM nationwide_weekly WHERE edition<>'' ORDER BY week_end DESC")]
        issue = json.loads(row[0])
        if archive and archive[0]['end'] == key:
            issue['source_checks'] = source_checks(db)
    return issue, archive
