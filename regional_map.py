"""Highlights for the public Regional fight map."""
import gzip
import json
import re
import unicodedata
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

from flask import url_for

from amateur_coverage import COVERAGE, event_bout_lineup, supplemental_bouts
from amateur_events import cached_amateur_lineup
from event_matchups import is_interview_kind
from regional_editorial import publication_time


MAP_ASSETS = Path(__file__).with_name('static') / 'regional-map'
STATE_SHAPES = json.loads((MAP_ASSETS / 'states.json').read_text('utf-8'))
STORY_LOCATIONS = json.loads((MAP_ASSETS / 'story-locations.json').read_text('utf-8'))
PLACE_ALIASES = {
    'hi': {'honolulu': 'urbanhonolulu'},
    'id': {'boise': 'boisecity'},
    'in': {'indianapolis': 'indianapoliscitybalance'},
    'tn': {'nashville': 'nashvilledavidsonmetropolitangovernmentbalance'},
    'ut': {'hebercity': 'heber'},
}
# The official venue address identifies the city even when the feed omits it.
# https://www.fresnofair.com/directions.aspx
VENUE_CITIES = {('ca', 'fresnofairgrounds1121schanceave'): 'fresno'}


def place_key(text):
    plain = unicodedata.normalize('NFKD', text.casefold())
    return re.sub(r'[^a-z0-9]', '', plain)


@lru_cache(maxsize=1)
def map_places():
    """Census Gazetteer city points prepared in the Fight Map projection."""
    states = defaultdict(dict)
    with gzip.open(MAP_ASSETS / 'places.tsv.gz', 'rt', encoding='utf-8') as rows:
        for row in rows:
            if row.startswith('#'):
                continue
            state, city, x, y = row.rstrip().split('\t')
            states[state.lower()][place_key(city)] = (city, float(x), float(y))
    return states


def event_location(state, state_name, venue):
    """Use an exact city in the listing for this state, or leave it off the map."""
    if not venue:
        return None
    text = re.sub(r'\s*\(venue (?:TBA|TBD)\)$', '', venue.strip(), flags=re.I)
    text = re.sub(r'[,\s]+(?:USA|United States)\.?$', '', text, flags=re.I)
    text = re.sub(r'\s+\d{5}(?:-\d{4})?$', '', text)
    match = re.search(r'[,\s]+(' + re.escape(state) + '|' + re.escape(state_name) + r')\.?$', text, re.I)
    if match:
        text = text[:match.start()]
    city = re.split(r'[,·|\n]', text)[-1].strip()
    key = VENUE_CITIES.get((state, place_key(text)), place_key(city))
    alias = PLACE_ALIASES.get(state, {}).get(key)
    point = map_places().get(state, {}).get(alias or key)
    if point and alias:
        return city.title(), point[1], point[2]
    return point


def state_edition(state, name, calendars, today):
    """Serialize the public coverage and calendar used by the state page."""
    locations = STORY_LOCATIONS.get(state, {}).get('locations', {})
    stories = []
    events = []
    past = []
    for sport, calendar in calendars.items():
        for story in calendar['coverage']:
            path = story['path']
            event_path = None
            if story.get('event_title'):
                event_path = url_for('amateur_event_page', slug=story['event_slug'])
            anchor = 'interview-' + story['story_slug'] if story['interview'] else story['story_slug']
            item = dict(sport=sport, title=story['title'], kind=story['kind'], link=path,
                        interview=story['interview'] or is_interview_kind(story['kind']),
                        event=story.get('event_title'), eventPath=event_path,
                        onCard=f'{event_path}#{anchor}' if event_path else path,
                        summary=story.get('summary'), venue=story.get('venue'),
                        day=story['published_on'])
            if story.get('guest'):
                item.update(guest=story['guest'], role=story.get('role', ''))
            if story.get('video'):
                item.update(video=True, onCard=path)
            if location := locations.get(story['event_slug']):
                item['city'] = location[0]
            # Sort using the same timezone-aware timestamps as the regional feed.
            stories.append((publication_time(story), path, item))
        for card in (*calendar['upcoming'], *calendar['past']):
            day = card['date']
            end = max(day, card.get('end_date') or day)
            bouts = card['bout_count']
            item = dict(sport=sport, title=card['name'], venue=card['venue'],
                        day=day.isoformat(), end=end.isoformat(),
                        link=url_for('amateur_event_page', slug=card['slug']),
                        bouts=f"{bouts} {'bout' if bouts == 1 else 'bouts'}" if bouts else '')
            if end < today:
                past.append(item)
                continue
            if card.get('lineup_info'):
                item['lineup'] = card['lineup_info']
            # A multi-day event that already started may still be in the calendar.
            if day >= today and (location := event_location(state, name, card['venue'])):
                item.update(zip(('city', 'x', 'y'), location))
            events.append(item)
    stories.sort(key=lambda entry: entry[:2], reverse=True)
    events.sort(key=lambda event: (event['day'], event['title'], event['link']))
    past.sort(key=lambda event: (event['end'], event['day'], event['title'], event['link']), reverse=True)
    return dict(name=name, mapFrom=today.isoformat(),
                stories=[item for _, _, item in stories], events=events, pastEvents=past)


def state_highlights(db_file, calendars, today, through):
    upcoming = []
    counts = {}
    for sport, cards in calendars.items():
        listed = [card for card in cards if today <= card['date'] <= through]
        counts[sport] = len(listed)
        upcoming.extend(dict(card, sport=sport) for card in listed)
    upcoming.sort(key=lambda card: (card['date'], card['name'], card['slug']))
    feature = None
    for card in upcoming:
        slug = card['slug']
        event = COVERAGE.get(slug, {})
        bouts = event_bout_lineup(event, cached_amateur_lineup(db_file, slug))
        bouts.extend(supplemental_bouts(event))
        if bouts:
            bout = next((row for row in bouts if 'title' in (row.get('details') or '').lower()), bouts[0])
            feature = dict(bout, event=card['name'], slug=slug)
            break
    return dict(counts=counts, next_card=next(iter(upcoming), None), bout=feature)
