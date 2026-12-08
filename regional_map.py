"""Highlights for the public Regional fight map."""
import json
from pathlib import Path

from amateur_coverage import COVERAGE, event_bout_lineup
from amateur_events import cached_amateur_lineup


STATE_SHAPES = json.loads(
    Path(__file__).with_name('static').joinpath('regional-map', 'states.json').read_text('utf-8')
)


def state_highlights(db_file, calendars, today, through):
    upcoming = []
    counts = {}
    for sport, cards in calendars.items():
        listed = [card for card in cards if card['date'] <= through
                  and card.get('end_date', card['date']) >= today]
        counts[sport] = len(listed)
        upcoming.extend(dict(card, sport=sport) for card in listed)
    upcoming.sort(key=lambda card: (card['date'], card['name'], card['slug']))
    feature = None
    for card in upcoming:
        slug = card['slug']
        event = COVERAGE.get(slug, {})
        bouts = event_bout_lineup(event, cached_amateur_lineup(db_file, slug))
        bouts.extend(event.get('promoter_bouts', ()))
        if bouts:
            bout = next((row for row in bouts if 'title' in (row.get('details') or '').lower()), bouts[0])
            feature = dict(bout, event=card['name'], slug=slug)
            break
    return dict(counts=counts, next_card=next(iter(upcoming), None), bout=feature)
