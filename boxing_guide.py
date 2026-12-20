"""Read spectator information from the matching USA Boxing WebPoint sanction."""
from datetime import date
import re

from bs4 import BeautifulSoup

from mma_discovery import comparable, local_day
from mma_gap_sources import DATE, MONTH


TIME = r'(?:1[0-2]|0?[1-9])(?::[0-5]\d)?\s*[ap]\.?m\.?'
DAY = rf'(?:(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday),\s*)?(?:{DATE}|\d{{1,2}}/\d{{1,2}}/20\d\d)'
SCHEDULE = re.compile(rf'({DAY})(?: \({TIME}(?: [-–] {TIME})?\))?(?: [-–] ({DAY})(?: \({TIME}\))?)?', re.I)
SESSION = re.compile(rf'\b(doors open|first (?:bell|bout)|bouts (?:begin|start))\s*(?:at\s*|[:–-]\s*)?({TIME})\b', re.I)
CONTACT = re.compile(r'@|https?:|\d{3}\D{0,4}\d{3}\D?\d{4}|\b(?:contact|email|call|phone)\b', re.I)


def session_facts(description, start, end):
    """Keep qualifiers attached to each session. Never include free-form contact or registration text."""
    text = ' '.join(description.get_text(' ', strip=True).split())
    if re.search(r'\b(?:multiple (?:sites|locations|venues)|location (?:change|tbd)|venue (?:change|tbd))\b', text, re.I):
        return None
    if re.search(r'\b(?:private (?:dinner )?show|invitation only|closed to the public)\b', text, re.I):
        return ['The organizer describes this as a private event.']
    facts = []
    if start == end:
        if not re.search(r'\b(?:if needed|tentative|subject to change)\b', text, re.I):
            for label, clock in SESSION.findall(text):
                facts.append(f'{label.capitalize()} at {clock}.')
        for line in description.select('p, li'):
            price = line.get_text(' ', strip=True)
            if re.fullmatch(r'(?:free admission|(?:general )?admission[: ]+\$\d{1,3}(?:\.\d\d)?)[.!]?', price, re.I):
                facts.append(price)
    else:
        # A tournament series can list a different site against each date.
        date_location = rf'^{MONTH}\s+\d{{1,2}}(?:st|nd|rd|th)?\s*[-–]\s*(?!if needed)\w'
        if any(re.match(date_location, node.get_text(' ', strip=True), re.I) for node in description.select('p, li')):
            return None
        # WebPoint's date range alone cannot establish which day a session belongs to.
        for group in description.select('ul'):
            heading = group.find_previous_sibling()
            if not heading:
                continue
            label = ' '.join(heading.get_text(' ', strip=True).split())
            day = re.fullmatch(r'(\w+), (\w+ \d{1,2})(?:, (20\d\d))?(?: [-–] (if needed))?', label, re.I)
            if not day:
                continue
            when = local_day(f'{day[2]}, {day[3] or start[:4]}')
            if not when or not start <= when <= end or day[1].lower() != date.fromisoformat(when).strftime('%A').lower():
                continue
            for action, clock in SESSION.findall(group.get_text(' ', strip=True)):
                facts.append(f'{label} — {action.lower()} at {clock}.')
    return list(dict.fromkeys(facts))[:8]


def boxing_evidence(slug, card, html, *, reviewed=False):
    event_id = re.fullmatch(r'boxing-(\d+)', slug)
    if not event_id or card.get('category') != 'boxing' or not re.fullmatch(
            rf'https://(?:usaboxing|usab)\.webpoint\.us/wp15/Events2/ViewEvt-wp\.php\?EventID={event_id[1]}',
            card.get('url', '')):
        return None
    soup = BeautifulSoup(html, 'html.parser')
    if (not soup.title or comparable(soup.title.get_text(strip=True)) != comparable(card['name'])
            or re.search(r'\b(?:cancell?ed|postponed|rescheduled)\b', soup.get_text(' ', strip=True), re.I)):
        return None
    fields = {}
    for label in soup.select('div.row > div.wp-blue'):
        key = label.get_text(strip=True)
        if key not in ('Date/Time', 'Site/Location', 'Sanction #', 'Host'):
            continue
        value = label.find_next_sibling('div')
        if key in fields or value is None:
            return None
        fields[key] = value
    if not {'Date/Time', 'Site/Location', 'Sanction #'} <= fields.keys():
        return None
    if not re.fullmatch(rf'\d{{2}}-\d{{2}}-{event_id[1]}', fields['Sanction #'].get_text(strip=True)):
        return None
    schedule = ' '.join(fields['Date/Time'].get_text(' ', strip=True).split())
    dates = SCHEDULE.fullmatch(schedule)
    start, end = card['date'], card.get('end_date') or card['date']
    if (not dates or local_day(dates[1]) != start or local_day(dates[2] or dates[1]) != end or end < start):
        return None

    lines = [' '.join(value.split()) for value in fields['Site/Location'].stripped_strings]
    venue = ', '.join(lines)
    if (len(lines) not in (3, 4) or len(venue) > 250 or CONTACT.search(venue)
            or re.search(r'\b(?:tbd|tba|unknown|to be (?:announced|determined)|pending)\b', venue, re.I)
            or not re.search('[a-z]', lines[0], re.I) or not re.match(r'\d', lines[1])):
        return None
    locality = re.sub(r'\s+\d{5}(?:-\d{4})?$', '', lines[-1])
    if not locality.lower().endswith(', ' + card['state'].lower()):
        return None
    if comparable(card['venue']) not in (comparable(locality), comparable(lines[0] + ' ' + locality)):
        return None

    facts = [f'USA Boxing lists {venue}.', f'USA Boxing event dates and schedule — {schedule}.']
    if 'Host' in fields:
        host = fields['Host'].get_text(' ', strip=True)
        if (len(host) <= 100 and not CONTACT.search(host)
                and re.search(r'\b(?:boxing|gym|academy|club|golden gloves)\b', host, re.I)):
            facts.append(f'USA Boxing lists {host} as host.')
    heading = soup.find('h4', string='Sanctioned Event Description')
    # A reported guide can describe each stop of a multi-venue series separately.
    if heading and not reviewed:
        description = heading.parent.parent.find_next_sibling('div', class_='pb-4')
        if description:
            sessions = session_facts(description, start, end)
            if sessions is None:
                return None
            facts.extend(sessions)
    return dict(venue=venue, facts=facts)
