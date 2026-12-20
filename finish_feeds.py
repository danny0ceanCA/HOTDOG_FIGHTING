"""Commission and promoter reports that can arrive independently of our calendar."""
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta
import json
import logging
from time import monotonic

from amateur_events import PACIFIC
import finish_louisiana
import finish_pennsylvania
import finish_promoter
import finish_soca
import finish_texas
from monday_finish import eligible_sheet
from ufc_events import fetch_document

log = logging.getLogger(__name__)
FEEDS = {
    'tx': (finish_texas, 'commission'),
    'pa': (finish_pennsylvania, 'commission'),
    'la': (finish_louisiana, 'commission'),
    'soca': (finish_soca, 'promoter'),
    'lfa': (finish_promoter, 'promoter'),
}
SOURCE_NAMES = {
    'tx': 'Texas Department of Licensing and Regulation',
    'pa': 'Pennsylvania State Athletic Commission',
    'la': 'Louisiana State Athletic Commission',
    'soca': 'SOCA Fights · Fight Club OC',
    'lfa': 'Legacy Fighting Alliance',
}
PREFIX = 'finish-feed:'
MAX_DOCUMENTS = 20
# Recheck the open weeks once when a reader changes, even with a warm cache.
READER_VERSIONS = {'la': 3, 'soca': 3, 'lfa': 3, 'tx': 2, 'pa': 2}


def cached_feeds(db):
    rows = db('SELECT job,checked,payload FROM nationwide_research WHERE job LIKE ? ORDER BY job',
              (PREFIX + '%',))
    for job, checked, payload in rows:
        key = job.removeprefix(PREFIX)
        if key in FEEDS:
            yield key, (checked, json.loads(payload))


def feed_sheets(db, start, end):
    for _, (_, saved) in cached_feeds(db):
        for sheet in saved['sheets']:
            if start <= sheet['date'] <= end:
                yield sheet


def source_checks(db):
    """Show only public index links and check times, never unpublished results."""
    return [dict(name=SOURCE_NAMES[key], url=FEEDS[key][0].INDEX,
                 checked=datetime.fromtimestamp(checked, PACIFIC), retry=saved['failed'])
            for key, (checked, saved) in cached_feeds(db)]


def read_feed(key, start, end, previous):
    """Refresh one source without discarding good reports on temporary outages."""
    module, authority = FEEDS[key]
    reports = {s['url']: s for s in previous if start.isoformat() <= s['date'] <= end.isoformat()}
    listed = set()
    deadline = monotonic() + 30
    failed = False

    def get(url):
        if monotonic() > deadline:
            raise TimeoutError('Result source deadline exceeded')
        return fetch_document(url, '*/*', allowed_hosts=module.DOMAINS)

    try:
        for index, (day, url, *metadata) in enumerate(module.discover(start, end, get)):
            if index >= MAX_DOCUMENTS or monotonic() > deadline:
                raise TimeoutError('Result source limit reached')
            listed.add(url)
            try:
                content = get(url)
                sheet = module.read_sheet(day, url, content, *metadata)
                if not sheet:
                    # Don't keep a disputed winner from an earlier reading.
                    # An outage or an unrelated page cannot revoke a result.
                    if key == 'lfa' and url in reports:
                        if finish_promoter.same_recap(day, url, content, reports[url]):
                            reports.pop(url)
                        else:
                            failed = True
                    elif url in reports and (content.startswith(b'%PDF-') or
                                             (key == 'soca' and finish_soca.recap(day, url, content))):
                        reports.pop(url)
                    continue
                actual = date.fromisoformat(sheet['date'])
                if sheet['url'] != url or not start <= actual <= end:
                    continue
                if authority == 'commission' and sheet['state'] != key:
                    continue
                sunday = actual + timedelta(days=6 - actual.weekday())
                if eligible_sheet(sheet, sunday):
                    reports[url] = dict(sheet, authority=authority)
                else:
                    reports.pop(url, None)
            except Exception as exc:
                # A broken PDF must not skip other reports in the same index.
                failed = True
                log.warning('Skipping %s report %s (%s)', key, url, type(exc).__name__)
        # Commission indexes cover the full date range. Promoter news pages
        # can roll older articles off the index while the results are valid.
        if authority == 'commission':
            reports = {url: report for url, report in reports.items() if url in listed}
    except Exception as exc:
        failed = True
        log.warning('Weekly index unavailable for %s (%s)', key, type(exc).__name__)
    return dict(sheets=[reports[url] for url in sorted(reports)], failed=failed)


def refresh_feeds(store, start, instant):
    """Revisit the open issue and gather the next one ahead of the Monday cutoff."""
    local = instant.astimezone(PACIFIC)
    end = local.date() - timedelta(days=1)
    if start > end:
        return
    now = int(instant.timestamp())
    with store.transaction() as db:
        saved = dict(cached_feeds(db))
    # No network requests inside database transactions. Only the main worker
    # thread reads or writes its persistent connection.
    due = {}
    for key in FEEDS:
        checked, last = saved.get(key, (0, {}))
        interval = 3600 if last.get('failed') else 12 * 3600
        if (last.get('reader_version', 1) != READER_VERSIONS.get(key, 1)
                or now - checked >= interval or last.get('through') != end.isoformat()
                or last.get('start') != start.isoformat()):
            due[key] = last.get('sheets', [])
    if not due:
        return
    with ThreadPoolExecutor(max_workers=3) as pool:
        jobs = {key: pool.submit(read_feed, key, start, end, sheets) for key, sheets in due.items()}
        for key, future in jobs.items():
            snapshot = future.result()
            snapshot.update(start=start.isoformat(), through=end.isoformat(),
                            reader_version=READER_VERSIONS.get(key, 1))
            store.save_research(PREFIX + key, now, snapshot)
            log.info('Monday Finish %s through %s: %d complete reports', key, end, len(snapshot['sheets']))
