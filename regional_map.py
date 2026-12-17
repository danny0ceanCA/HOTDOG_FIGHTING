"""Highlights for the public Regional fight map."""
import json
from pathlib import Path

from flask import url_for

from amateur_coverage import COVERAGE, event_bout_lineup
from amateur_events import cached_amateur_lineup
from regional_editorial import publication_time


MAP_ASSETS = Path(__file__).with_name('static') / 'regional-map'
STATE_SHAPES = json.loads((MAP_ASSETS / 'states.json').read_text('utf-8'))
STORY_LOCATIONS = json.loads((MAP_ASSETS / 'story-locations.json').read_text('utf-8'))


def state_edition(state, name, calendars):
    """Serialize the public coverage and calendar used by the state page."""
    map_data = STORY_LOCATIONS.get(state, {})
    locations = map_data.get('locations', {})
    features = {item['path']: item['side'] for item in map_data.get('featured', ())}
    stories = []
    events = []
    for sport, calendar in calendars.items():
        for story in calendar['coverage']:
            path = story['path']
            event_path = None
            if story.get('event_title'):
                event_path = url_for('amateur_event_page', slug=story['event_slug'])
            anchor = 'interview-' + story['story_slug'] if story['interview'] else story['story_slug']
            item = dict(sport=sport, title=story['title'], kind=story['kind'], link=path,
                        event=story.get('event_title'), eventPath=event_path,
                        onCard=f'{event_path}#{anchor}' if event_path else path,
                        summary=story.get('summary'), venue=story.get('venue'),
                        day=story['published_on'])
            if location := locations.get(story['event_slug']):
                item.update(zip(('city', 'x', 'y'), location))
            if path in features:
                item['side'] = features[path]
            # Sort using the same timezone-aware timestamps as the regional feed.
            stories.append((publication_time(story), path, item))
        for card in calendar['upcoming']:
            day = card['date']
            end = max(day, card.get('end_date') or day)
            bouts = card['bout_count']
            events.append(dict(sport=sport, title=card['name'], venue=card['venue'],
                               day=day.isoformat(), end=end.isoformat(),
                               link=url_for('amateur_event_page', slug=card['slug']),
                               bouts=f"{bouts} {'bout' if bouts == 1 else 'bouts'}" if bouts else ''))
    stories.sort(key=lambda entry: entry[:2], reverse=True)
    events.sort(key=lambda event: (event['day'], event['title'], event['link']))
    return dict(name=name, stories=[item for _, _, item in stories], events=events,
                featured=list(features))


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
