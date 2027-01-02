"""Fight For It's public matchmaking calendar covers both Carolinas."""
from datetime import datetime
import logging
import re

from bs4 import BeautifulSoup


log = logging.getLogger(__name__)
SCHEDULE = 'https://matchmaker.unifoursoftware.com/'
STORE = 'https://store.atlanticmma.com/'

# Checked against the promoter's ticket descriptions on Jan 1, 2027. Each
# lists kickboxing prelims and an MMA main card but omits the year. The
# matchmaker provides the full date and city but typically omits the sport.
GREENVILLE = 'Phillis Wheatley Center, Greenville, SC'
MMA_TICKETS = {
    ('31', '2027-02-20', GREENVILLE): STORE + 'products/fight-for-it-xxxi',
    ('32', '2027-03-20', GREENVILLE): STORE + 'products/fight-for-it-xxxii',
    ('33', '2027-04-24', GREENVILLE): STORE + 'products/fight-for-it-xxxiii',
}


def cards(state, label, url, html):
    # The seed is in NC. Only the location in the same event row establishes
    # the actual state. Never use the promoter's business address.
    page = BeautifulSoup(html, 'html.parser')
    rows = page.select('.event-list .event-row')
    if not rows:
        schedule = page.select_one('.event-list')
        if schedule and re.fullmatch(r'No upcoming events[.!]?', schedule.get_text(' ', strip=True), re.I):
            return []
        raise ValueError('Missing Fight For It schedule')
    verified, pending = {}, []
    for row in rows:
        info = row.select_one('.event-info')
        if not info:
            raise ValueError('Missing Fight For It details')
        value = info.get_text(' ', strip=True)
        if re.search(r'\b(?:postponed|cancell?ed|tentative|tba|tbd)\b', value, re.I):
            continue
        code = info.select_one('.event-code')
        name = info.select_one('.event-name')
        title = name and re.fullmatch(r'Fight For It (\d+)(?:[: -]+MMA)?', name.get_text(strip=True), re.I)
        blocks = info.select('.event-meta-block')
        if (not title or not code or code.get_text(strip=True) != 'FFI' + title[1] or len(blocks) != 2
                or not blocks[0].strong or not blocks[1].strong or not blocks[1].span):
            raise ValueError('Unrecognized Fight For It event')
        number = title[1]
        when = blocks[0].strong.get_text(strip=True)
        day = datetime.strptime(when, '%A, %B %d, %Y')
        location = blocks[1].span.get_text(strip=True)
        address = re.fullmatch(r'[^,]+, (NC|SC)', location)
        venue = blocks[1].strong.get_text(strip=True)
        if not when.startswith(day.strftime('%A,')) or not address or not venue:
            raise ValueError('Invalid Fight For It date or venue')
        region = address[1].lower()
        date = day.date().isoformat()
        place = f'{venue}, {location}'
        ticket = MMA_TICKETS.get((number, date, place), '')
        if ticket and not row.find('a', href=[STORE, ticket]):
            raise ValueError('Missing Fight For It ticket reference')
        sport = info.select_one('.event-sport')
        discipline = sport.get_text(' ', strip=True) if sport else title[0]
        if (sport or not ticket) and not re.search(r'\bMMA\b|mixed martial arts', discipline, re.I):
            pending.append(number)
            continue
        card = dict(slug=f'{region}-fight-for-it-{number}', state=region, category='mma',
                    sport_label='MMA & Kickboxing' if ticket else 'MMA',
                    name=f'Fight For It {number}', date=date, end_date=date, venue=place,
                    source=label, url=url, ticket_url=ticket)
        if number in verified and verified[number] != card:
            raise ValueError('Conflicting Fight For It listings')
        verified[number] = card
    if pending:
        log.warning('Fight For It events awaiting discipline confirmation: %s', ', '.join(pending))
        if not verified:
            raise ValueError('Unconfirmed event sport')
    return list(verified.values())
