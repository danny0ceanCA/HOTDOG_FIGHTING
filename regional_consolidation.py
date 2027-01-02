"""Shared event identities for the scanner and the public Fight Map."""
from html import unescape
import re
from urllib.parse import unquote

from regional_event_aliases import ALIASES_BY_EVENT, REGIONAL_EVENT_ALIASES


FURY_128 = 'registry-2fe0ed49-ad0b-400f-b743-845724236346'
FURY_128_AMATEUR = 'registry-fcbcdc07-53d3-4dbe-b9af-3a98e9b8298e'
FURY_SECTIONS = (
    'https://combatreg.com/events/Fury-Fighting-Championship-128:' + FURY_128[9:],
    'https://combatreg.com/events/Fury-Amateur-Series-FFC128:' + FURY_128_AMATEUR[9:],
)
CHOSEN_FEW = 'registry-a58bee4b-7f52-473b-a489-9f963cd1093f'
EMPTY_CHOSEN_FEW = 'registry-bd0d2d76-f7f7-408d-8f20-45975fe124b7'
CHOSEN_FEW_URL = 'https://combatreg.com/events/Chosen-Few-FC-30:' + CHOSEN_FEW[9:]
FIERCE_56 = 'registry-4b6c5fff-e6e3-4565-8193-1a70e2476cf5'
COGA_96 = 'wa-coga-96'

# Each primary already owns the roster. Keep an official fallback for a new
# installation or an outage without overwriting the registry's live evidence.
PROMOTER_PAGES = {
    FIERCE_56: 'ut-fierce-fc-56',
    'registry-19558c30-5624-43c5-acd3-ed6ac36ceff9': 'wa-tfl-mma-11',
    'registry-8099e1b7-a0b4-49e3-8105-a2c8b3abd328': 'tx-fury-amateur-series-63',
}

# These public ticket links originally existed only on alternate listings.
# Retain them even when the alternate is never inserted on a clean scan.
TICKETS = {
    'mma-559-fights-130-mun6f9ok':
        'https://www.eventbrite.com/e/559-fights-130-next-gen-6-mma-live-visalia-convention-center-tickets-2005551474448',
    'mma-a1-combat-prospect-series-4-mxfb31kn':
        'https://www.eventbrite.com/e/urijah-fabers-a1-combat-prospect-series-4-tickets-2006365582467',
    'mma-zhong-luo-cage-fight-series-l1933':
        'https://www.eventbrite.com/e/zhong-luo-cage-fighting-series-18-tickets-2004881683084',
    'registry-3f0d5304-5504-4733-9368-a4c78d0f4cd8':
        'https://coachlinkbooking.com/events/ck-fighting-6-last-one-standing-2027-02-20',
    'registry-29663d7c-4613-4eb7-a7fc-adb1402e9cb5':
        'https://www.simpletix.com/e/elevate-mma-feb-5th-2027-tickets-306237',
}


def public_links(slug, card, alternates, sources):
    """Retain alternate links separately from the primary's verification inputs."""
    tickets, links = [], []
    seen = set()

    def add(url, label=None):
        if isinstance(url, str) and url.startswith('https://') and url not in seen:
            seen.add(url)
            if label is None:
                tickets.append(url)
            else:
                links.append((label, url))

    add(card.get('ticket_url'))
    add(TICKETS.get(slug))
    for other in alternates:
        add(other.get('ticket_url'))
    seen.add(card['url'])
    for label, url in sources:
        add(url, label)
    for other in alternates:
        add(other.get('url'), other.get('source') or 'Event listing')
    return tickets, links


def corrected_listing(slug, card):
    """Correct only the reviewed revision. Do not mask later reschedules."""
    if slug == COGA_96 and card['date'] == '2027-02-22':
        return dict(card, date='2027-02-27', end_date='2027-02-27')
    if slug == FIERCE_56 and card['date'] == '2027-02-06' and 'utah state fairpark' in card['venue'].lower():
        return dict(card, venue='Black Rock Mountain Resort, Heber City, UT')
    if slug == CHOSEN_FEW and card['date'] == '2027-02-06' and EMPTY_CHOSEN_FEW[9:] in unquote(card['url']):
        return dict(card, url=CHOSEN_FEW_URL)
    return card


def _words(value):
    return ' '.join(re.findall(r'[^\W_]+', unescape(value or '').casefold()))


def _series(title):
    # A numbered series can have a subtitle or an abbreviated promotion.
    # Require the same edition. Never equate all instances of an acronym.
    name = _words(title)
    name = re.sub(r'^urijah faber s ', '', name)
    for prefix, pattern in (
        ('fury fc', r'fury (?:fc|fighting championship)'),
        ('fierce fc', r'fierce (?:fc|fighting championship)'),
        ('pfc', r'(?:pfc|peak fighting championship)'),
        ('tfl', r'(?:total fight league|tfl mma)'),
        ('wcf', r'(?:fxc presents )?west coast fighting'),
        ('zhong luo', r'zhong luo cage fight(?:ing)? series'),
        ('ufc', r'ufc fight night'),
        ('', r'(?:559 fights|a1 combat prospect series|ck fighting|fury amateur series|synergy fc|coga|wfc)'),
    ):
        if match := re.match(rf'^({pattern}) (\d+)\b', name):
            return prefix or match[1], match[2]
    return None


def _venue_matches(a, b):
    if not a or not b:
        return False
    short, long = sorted((_words(a), _words(b)), key=len)
    return bool(short and (short == long or (len(short) >= 8 and long.startswith(short + ' '))))


def matching_show(card, known):
    """Match a re-keyed source only on strong corroborating event details."""
    if not card.get('calendar_visible', True):
        return None
    key = card.get('slug')
    title = _words(card['name'])
    series = _series(title)
    matches = set()
    for slug, (sport, previous) in known.items():
        if (sport != card['category'] or previous['state'] != card['state']
                or previous['date'] != card['date'] or not previous.get('calendar_visible', True)):
            continue
        canonical = REGIONAL_EVENT_ALIASES.get(slug, slug)
        if canonical == key or canonical not in known:
            continue
        if not _venue_matches(card.get('venue'), previous.get('venue')):
            continue
        other = _words(previous['name'])
        if (series and _series(other) == series) or (
                title and title == other and (slug in REGIONAL_EVENT_ALIASES or canonical in ALIASES_BY_EVENT)):
            matches.add(canonical)
    return next(iter(matches)) if len(matches) == 1 else None
