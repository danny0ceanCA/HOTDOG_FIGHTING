"""Readers for western promoters, host venues and the Texas public schedule."""
import csv
from datetime import datetime
from io import StringIO
import json
import re

from bs4 import BeautifulSoup

from mma_discovery import fetch_source
from mma_gap_sources import as_card, day_from_text, link, text
from regional_calendar_readers import UNCONFIRMED


MAX_DETAILS = 12
URLS = {
    'Tuff-N-Uff': 'https://tuffnuff.com/events/',
    'Full Contact Fighting Federation': 'https://www.cagedpromotions.com/upcoming-events',
    'Spokane Tribe Resort & Casino': 'https://spokanetribecasino.com/upcoming-events/',
    'Elevate Fighting Championship': 'https://elevatefcmma.simpletix.com/',
}


def schedule(html, selector):
    rows = BeautifulSoup(html, 'html.parser').select(selector)
    if not rows:
        raise ValueError('Missing event schedule rows')
    return rows


def detail_html(url, host):
    final, html = fetch_source(url, (host,))
    if final != url:
        raise ValueError('Unexpected calendar redirect')
    return html


def confirmed_card(state, label, url, name, when, venue, ticket=''):
    card = as_card(state, label, url, name, when, venue, ticket)
    if card:
        yield card


def central_california(state, label, url, html):
    # The public schedule is a literal array in the site's versioned front-end
    # bundle. Read the named fields as text, without running any JavaScript.
    scripts = schedule(html, 'script[type="module"][src]')
    asset = next((node['src'] for node in scripts if re.fullmatch(r'/assets/index-[\w-]+\.js', node['src'])), '')
    if not asset:
        raise ValueError('Missing 559 Fights schedule bundle')
    bundle = detail_html('https://www.559fights.com' + asset, 'www.559fights.com')
    schedules = re.findall(r'\{id:\d+,name:"559 Fights \d+",[^{}]{1,1800}\}', bundle)
    found = False
    for item in schedules:
        fields = dict(re.findall(r'(?:[,{])(\w+):"([^"\\]*)"', item))
        if not {'name', 'date', 'location', 'venue', 'status', 'subtitle'} <= fields.keys():
            continue
        found = True
        if (not fields['venue'] or fields['status'].upper() != 'ON SALE NOW'
                or not re.search(r'\bMMA\b', fields['subtitle'], re.I)
                or not fields['location'].endswith(', CA') or UNCONFIRMED.search(fields['subtitle'])):
            continue
        ticket = fields.get('ticketUrl', '')
        if not re.fullmatch(r'https://www\.eventbrite\.com/e/559-fights-[\w-]+', ticket):
            ticket = ''
        venue = f"{fields['venue']}, {fields['location']}"
        yield from confirmed_card(state, label, url, fields['name'], fields['date'], venue, ticket)
    if not found:
        raise ValueError('Missing 559 Fights event records')


def tuff_n_uff(state, label, url, html):
    for row in schedule(html, 'article.tnu-event-card, article.tnue-card'):
        if UNCONFIRMED.search(row.get_text(' ', strip=True)):
            continue
        if 'tnue-card' in row['class']:
            name = text(row, '.tnue-body h3')
            when = text(row, '.tnue-meta')
            location = text(row, '.tnue-body h3 + p')
            if not re.match(r'UPCOMING\s*\|', when, re.I):
                raise ValueError('Unknown Tuff-N-Uff event status')
        else:
            name = text(row, 'h2')
            when = text(row, 'time')
            venue = text(row, '.tnu-event-card-meta strong')
            city = text(row, '.tnu-event-card-meta span')
            location = f'{venue}, {city}'
        detail = link(row, 'a[href*="/event/"]', url)
        title = re.match(r'Tuff-N-Uff (\d+)\b', name, re.I)
        if (not day_from_text(when) or not title or not re.fullmatch(r'.+, [^,]+, [A-Z]{2}', location)
                or not re.fullmatch(rf'https://tuffnuff\.com/event/(?:tuff-n-uff-)?{title[1]}(?:-[\w-]+)?/?', detail)):
            raise ValueError('Unrecognized Tuff-N-Uff card')
        if location.endswith(', NV'):
            yield from confirmed_card(state, label, detail, name, when, location)


def rage_in_the_cage(state, label, url, html):
    # The site describes several sports and also lists giveaway dates. Only
    # use the discipline and date attached to the next-event announcement.
    for row in schedule(html, 'section#event-info'):
        top = row.select_one('.event-access-top')
        if not top or not text(top, '.eyebrow').upper().startswith('NEXT EVENT'):
            raise ValueError('Missing Rage in the Cage announcement')
        sport = text(top, 'h2')
        when = top.select_one('time[datetime]')
        if UNCONFIRMED.search(top.get_text(' ', strip=True)):
            continue
        if not sport or not when or day_from_text(when.get_text(strip=True)) != when['datetime']:
            raise ValueError('Unverified Rage in the Cage date or discipline')
        mma = re.search(r'\b(?:MMA|mixed martial arts)\b', sport, re.I)
        boxing = re.search(r'\bboxing\b', re.sub(r'\bkick[- ]?boxing\b', '', sport, flags=re.I), re.I)
        if not mma and not boxing:
            if re.search(r'\b(?:kick[- ]?boxing|muay thai)\b', sport, re.I):
                continue
            raise ValueError('Unconfirmed event sport')
        venue = next((text(dt.parent, 'dd') for dt in row.select('.event-access-facts dt')
                      if dt.get_text(strip=True).casefold() == 'venue'), '')
        address = row.select_one('.event-access-details p')
        city = list(address.stripped_strings)[-1] if address and address.get_text(strip=True) else ''
        if not venue or not re.fullmatch(r'.+, (?:Arizona|AZ)', city, re.I):
            raise ValueError('Unverified Rage in the Cage venue')
        card = as_card(state, label, url, label, when.get_text(strip=True), f'{venue}, {city}')
        if card:
            card.update(category='mma' if mma else 'boxing', sport_label=sport)
            yield card


def fcff(state, label, url, html):
    found = False
    for row in schedule(html, 'h2'):
        value = row.get_text(' ', strip=True)
        match = re.fullmatch(r'Rumble at the Roseland #?(\d+) (.+?) - Roseland Theater in Portland, OR', value, re.I)
        if not match or not day_from_text(match[2]):
            continue
        found = True
        yield from confirmed_card(state, label, url, 'Rumble at the Roseland ' + match[1], match[2],
                                  'Roseland Theater, Portland, OR')
    if not found:
        raise ValueError('Missing FCFF schedule')


def roseland(state, label, url, html):
    # The list omits the year. Require the matching venue event's complete
    # local date and address, including on calendars that span New Year's.
    seen = set()
    for row in schedule(html, '.rhpSingleEvent'):
        name = text(row, '.rhp-event__title--list')
        title = re.fullmatch(r'Rumble at the Roseland #?(\d+)', name, re.I)
        if not title or UNCONFIRMED.search(row.get_text(' ', strip=True)):
            continue
        detail = link(row, 'a[href*="/event/rumble-at-the-roseland-"]', url)
        expected = f'https://roselandpdx.com/event/rumble-at-the-roseland-{title[1]}/roseland-theater/portland-oregon/'
        if detail != expected:
            raise ValueError('Unknown Roseland event link')
        if detail in seen:
            continue
        if len(seen) >= MAX_DETAILS:
            break
        seen.add(detail)
        page = detail_html(detail, 'roselandpdx.com')
        for script in schedule(page, 'script[type="application/ld+json"]'):
            event = json.loads(script.get_text())
            if (not isinstance(event, dict) or event.get('@type') != 'Event' or event.get('url') != detail
                    or event.get('name') != name):
                continue
            venue = event.get('location')
            if (not isinstance(venue, dict) or venue.get('name') != 'Roseland Theater'
                    or not str(venue.get('address', '')).endswith(', Portland, Oregon')):
                raise ValueError('Unverified Roseland venue')
            if re.search('cancell?ed|postponed', str(event.get('eventStatus')), re.I):
                break
            day = datetime.fromisoformat(str(event.get('startDate'))).strftime('%B %d, %Y')
            yield from confirmed_card(state, label, detail, 'Rumble at the Roseland ' + title[1], day,
                                      'Roseland Theater, Portland, OR')
            break
        else:
            raise ValueError('Missing matching Roseland detail')


def spokane(state, label, url, html):
    found = False
    for row in schedule(html, '.jet-listing-grid__item'):
        name = text(row, 'h2 a')
        when = text(row, '.jet-listing-dynamic-field__content')
        detail = link(row, 'h2 a', url)
        if (not name or not day_from_text(when)
                or not re.fullmatch(r'https://spokanetribecasino\.com/spokane-live-events/[\w-]+/?', detail)):
            continue
        found = True
        if re.search(r'\bMMA\b', name, re.I) and not UNCONFIRMED.search(row.get_text(' ', strip=True)):
            yield from confirmed_card(state, label, detail, name, when,
                                      'Spokane Live, Spokane Tribe Resort & Casino, Airway Heights, WA')
    if not found:
        raise ValueError('Missing Spokane Live listings')


def front_street(state, label, url, html):
    page = BeautifulSoup(html, 'html.parser')
    rows = page.select('.e-loop-item.type-event')
    if not rows:
        heading = page.find('h3', string=re.compile(r'^\s*Upcoming Fights\s*$', re.I))
        section = heading.find_parent(class_='e-con-inner') if heading else None
        if section and section.select_one('.elementor-widget-loop-grid .e-loop-nothing-found-message'):
            return
        raise ValueError('Missing Front Street Fights schedule')
    found = False
    for row in rows:
        name = text(row, 'h4')
        title = re.fullmatch(r'Front Street Fights (\d+)', name, re.I)
        detail = link(row, 'a[href*="/events/front-street-fights-"]', url)
        if not title or detail != f'https://idahocentralarena.com/events/front-street-fights-{title[1]}/':
            continue
        value = row.get_text(' ', strip=True)
        if not day_from_text(value):
            continue
        found = True
        if not UNCONFIRMED.search(value):
            yield from confirmed_card(state, label, detail, name, value, 'Idaho Central Arena, Boise, ID')
    if not found:
        raise ValueError('Missing Front Street Fights listings')


def king_of_the_cage(state, label, url, html):
    links = schedule(html, 'a[href^="https://www.cdacasino.com/event/king-of-the-cage-"]')
    for detail in list(dict.fromkeys(item['href'] for item in links))[:MAX_DETAILS]:
        if not re.fullmatch(r'https://www\.cdacasino\.com/event/king-of-the-cage-[\w-]+/?', detail):
            continue
        page = BeautifulSoup(detail_html(detail, 'www.cdacasino.com'), 'html.parser')
        name = text(page, 'h1')
        when = text(page, '.tribe-events-start-date')
        # Tribe drops the year from visible dates after New Year's Day.
        stamp = page.select_one('.tribe-events-start-date[title]')
        if stamp and re.fullmatch(r'\d{4}-\d{2}-\d{2}', stamp['title']):
            if not day_from_text(when):
                when = f"{when}, {stamp['title'][:4]}"
            if day_from_text(when) != stamp['title']:
                raise ValueError('Inconsistent King of the Cage venue date')
        venue = text(page, '.tribe-venue')
        if (not re.match(r'King of the Cage\b', name, re.I) or not venue or not day_from_text(when)
                or text(page, '.tribe-region') != 'ID' or text(page, '.tribe-locality') != 'Worley'):
            raise ValueError('Unverified King of the Cage venue listing')
        if not UNCONFIRMED.search(f'{name} {when} {venue}'):
            yield from confirmed_card(state, label, detail, 'King of the Cage', when, f'{venue}, Worley, ID')


def peak(state, label, url, html):
    found = False
    for row in schedule(html, '[data-framer-name="Upcoming"] [data-framer-name="Info Stack"]'):
        name = re.fullmatch(r'PFC (\d+)', text(row, '[data-framer-name="Event Name"]'))
        when = text(row, '[data-framer-name="Date"]')
        venue = text(row, '[data-framer-name="Location"]')
        if not name or not day_from_text(when) or not venue:
            continue
        detail = link(row.find_parent(attrs={'data-framer-name': 'Upcoming'}), f'a[href$="/events/pfc-{name[1]}"]', url)
        if detail != f'https://www.peakfighting.com/events/pfc-{name[1]}':
            continue
        found = True
        if venue.upper().endswith(', TX') and not UNCONFIRMED.search(row.get_text(' ', strip=True)):
            yield from confirmed_card(state, label, detail, 'Peak Fighting Championship ' + name[1], when,
                                      venue.replace(' | ', ', '))
    if not found:
        raise ValueError('Missing Peak Fighting schedule')


def elevate(state, label, url, html):
    # SimpleTix keeps archived shows in the Upcoming Events list.
    events = {}
    for row in schedule(html, '#showlist .list-box a.links[href]'):
        if text(row, '.red-label').casefold() == 'event is over' or UNCONFIRMED.search(row.get_text(' ', strip=True)):
            continue
        name = text(row, 'h4')
        if not re.search(r'\bMMA\b', name, re.I):
            continue
        detail = row['href']
        if not re.fullmatch(r'https://www\.simpletix\.com/e/elevate-[\w-]+-tickets-\d+', detail):
            raise ValueError('Unrecognized Elevate ticket link')
        date_field = text(row, '.event_date_time').partition(' ')[0]
        day = datetime.strptime(date_field, '%m/%d/%Y').strftime('%B %d, %Y')
        events[detail] = (name, day)
        if len(events) == MAX_DETAILS:
            break
    for detail, (name, day) in events.items():
        page = BeautifulSoup(detail_html(detail, 'www.simpletix.com'), 'html.parser')
        if text(page, 'h1.st_event_title') != name:
            raise ValueError('Mismatched Elevate event title')
        if re.search(r'\b(?:this event is now over|event (?:is )?(?:cancell?ed|postponed))\b',
                     page.get_text(' ', strip=True), re.I):
            continue
        venue = text(page, '.st_event_basic_info .st_location p')
        address = text(page, '.st_event_basic_info .st_location')
        location = re.search(r',\s*(?:Texas|TX)\s+\d{5}\b', address, re.I)
        if venue and location:
            yield from confirmed_card(state, label, detail, name, day, address, detail)


def texas(state, label, url, html):
    # TDLR renders its upcoming and past calendars from this same public CSV.
    schedule(html, 'main #mma-events')
    data = detail_html('https://www.tdlr.texas.gov/sports/_events-list.csv', 'www.tdlr.texas.gov')
    try:
        rows = list(csv.reader(StringIO(data.lstrip('\ufeff')), skipinitialspace=True))
    except csv.Error as error:
        raise ValueError('Malformed Texas events file') from error
    if not rows or rows[0] != ['DATE', 'PROMOTER', 'CATEGORY', 'LOCATION', 'RESULTS', 'NOTES']:
        raise ValueError('Unsupported Texas schedule columns')
    for row in rows[1:]:
        if len(row) != 6:
            continue
        date_text, name, sport, city, results, _ = (cell.strip() for cell in row)
        if results or not name or not city or UNCONFIRMED.search(' '.join(row)):
            continue
        if sport.upper() in ('MMA', 'AMATEUR MMA', 'MMA AMATEUR', 'AMMA', 'MIXED MARTIAL ARTS', 'AMATEUR MIXED MARTIAL ARTS'):
            category = 'mma'
        elif sport.upper() in ('BOXING', 'BOX', 'AMATEUR BOXING'):
            category = 'boxing'
        else:
            continue
        try:
            day = datetime.strptime(date_text, '%m/%d/%Y').strftime('%B %d, %Y')
        except ValueError:
            continue
        card = as_card(state, label, url, name, day, city + ', TX')
        if card:
            card.update(listing_only=True, category=category, sport_label=sport)
            card['slug'] = f"tx-commission-{category}-" + card['slug'].split('-')[-1]
            yield card


READERS = {
    '559 Fights': central_california,
    'Tuff-N-Uff': tuff_n_uff,
    'Rage in the Cage': rage_in_the_cage,
    'Full Contact Fighting Federation': fcff,
    'Roseland Theater': roseland,
    'Spokane Tribe Resort & Casino': spokane,
    'Front Street Fights': front_street,
    'King of the Cage': king_of_the_cage,
    'Peak Fighting Championship': peak,
    'Elevate Fighting Championship': elevate,
    'Texas Department of Licensing and Regulation events': texas,
}
