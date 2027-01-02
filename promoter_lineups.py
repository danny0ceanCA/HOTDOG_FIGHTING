"""Event-specific sources for fight cards published outside the calendar listing."""
import re
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

from mma_discovery import EXCLUDED, comparable, event_page
from mma_gap_sources import day_from_text, public_schedule_data
from northwest_cards import EMERALD_QUEEN, WFC_202


BARE_INTENTIONS = 'vt-event-bc815907cc33a15b7f'
NFC_195 = 'ga-nfc-195'
COMBAT_ZONE_95 = 'nh-event-89e8ef60ae2e7ac419'
FIGHT_CARDS = {
    BARE_INTENTIONS: ('DonnyBrooke fight card', 'https://donnybrookefightpromotions.com/tc-events/bare-intentions/'),
    NFC_195: ('NFC 195 fight card', 'https://www.nfcfighting.com/nfc195'),
    COMBAT_ZONE_95: ('Combat Zone fight card', 'https://www.czmma.com/fight-card'),
    WFC_202: EMERALD_QUEEN,
}

# These posters carry the full names and divisions only in the image. Require the
# reviewed asset to still appear in the event gallery on each check.
NFC_POSTERS = {
    '35800398-b887-4f64-a02c-2bdf641eb4b1/NFC195_Leach_Scalise.jpg':
        ('Kris Leach', 'Shayna Scalise', 'Flyweight MMA'),
    'cd90d71b-d92e-4356-b7d5-ed0cb780c1fa/Unknown.jpeg':
        ('Jaral Bowman', 'Kiara West', 'Featherweight MMA'),
    '852f6abc-349b-4fff-b494-700a32e2e5fa/NFC195_Mullins_Greer-2.jpg':
        ('Collin Mullins', 'Thomas Greer', 'Bantamweight MMA'),
    '9327f4f2-de81-47fd-94f6-4d514262b4c8/NFC195_Bjork_Melton-2.jpg':
        ('Zach Bjork', 'Davin Melton', 'Bantamweight MMA'),
    '7fa2a0f1-3a63-4d01-95b0-47ded9330783/NFC195_Reyes_Renteria.jpg':
        ('Aaron Reyes', 'Miguel Renteria', 'Lightweight MMA'),
    'ec7a303c-29f0-4d5b-aa48-7f92efbebf8f/NFC195_McDaniel_Sims.jpg':
        ('Kanoti McDaniel', 'Allen Sims', 'Flyweight MMA'),
}

# Combat Zone's public captions give surnames only. The posters identify the
# rules. Keep the two specialty bouts on the event page, outside MMA coverage.
CZ_POSTERS = {
    'Rosa-Pilla': ('Rosa', 'Pilla', 'Pro MMA title · 145 lb'),
    'Teer-Bilodeau': ('Teer', 'Bilodeau', 'Pro MMA · 170 lb'),
    'Chiasson-Oracio': ('Chiasson', 'Oracio Jr', 'Pro kickboxing · 4 oz gloves · 205 lb'),
    'Shakir-Howard': ('Shakir', 'Howard', 'Pro MMA · 170 lb'),
    'Shawdee-Thomas': ('Shawdee', 'Thomas', 'Bare-knuckle bout · 185 lb · rules pending clarification'),
}


def named_pair(text):
    names = re.split(r'\s+vs\.?\s+', text.strip(), flags=re.I)
    if len(names) != 2 or comparable(names[0]) == comparable(names[1]) or EXCLUDED.search(text):
        return None
    word = r"[^\W\d_](?:[^\W\d_]|['’.-])*"
    if all(re.fullmatch(rf"{word}(?: {word}){{1,5}}", name) for name in names):
        return tuple(names)


def donnybrooke(card, html):
    soup = BeautifulSoup(html, 'html.parser')
    heading = soup.select_one('h1.wp-block-post-title')
    content = soup.select_one('.entry-content')
    if not heading or not content or comparable(heading.get_text(strip=True)) != 'bare intentions':
        return []
    when = content.select_one('.tc_event_date_title_front')
    where = content.select_one('.tc_event_location_title_front')
    if (not when or day_from_text(when.get_text(strip=True)) != card['date'] or not where
            or not re.search(r'DoubleTree by Hilton.*South Burlington, VT', where.get_text(' ', strip=True))
            or re.search(r'\b(?:cancell?ed|postponed)\b', content.get_text(' ', strip=True), re.I)):
        return []
    bouts = []
    for node in content.select('p'):
        row = re.fullmatch(r'(\d{2,3}) MMA (.+)', ' '.join(node.get_text(' ', strip=True).split()))
        if row and (pair := named_pair(row[2])):
            bouts.append((*pair, f'MMA · {row[1]} lb'))
    return bouts


def combat_connect(card, html):
    root = event_page('vt', card, html)
    if not root:
        return []
    # The whole mixed card is a single text node. Match each complete bullet.
    bouts = []
    for block in root.find_all(string=re.compile(r'FEATURED MATCHUPS', re.I)):
        for line in block.split('•')[1:]:
            row = re.fullmatch(r'(.+?)\s+[—–-]\s+(\d{2,3}) lb MMA', line.strip().split('\n')[0].strip(), re.I)
            if row and (pair := named_pair(row[1])):
                bouts.append((*pair, f'MMA · {row[2]} lb'))
    return bouts


def nfc(card, html):
    soup = BeautifulSoup(html, 'html.parser')
    heading = soup.select_one('h1#nfc195-title')
    venue = soup.select_one('.nfc195-venue-title')
    if (not heading or comparable(heading.get_text(strip=True)) != comparable(card['name'])
            or not soup.select_one(f'.nfc195-date time[datetime="{card["date"]}"]')
            or not venue or comparable(venue.get_text(strip=True)) != comparable(card['venue'].split(',')[0])
            or re.search(r'\b(?:cancell?ed|postponed)\b', soup.get_text(' ', strip=True), re.I)):
        return []
    bouts = []
    for node in heading.parent.select('p.nfc195-match'):
        rules = node.find_next_sibling()
        pair = named_pair(node.get_text(' ', strip=True))
        if pair and rules and rules.get_text(' ', strip=True) == 'NFC MMA Flyweight Championship':
            bouts.append((*pair, 'NFC flyweight MMA title'))
    for image in soup.select('img[data-src]'):
        url = urlsplit(image['data-src'])
        if url.hostname == 'images.squarespace-cdn.com':
            poster = '/'.join(url.path.split('/')[-2:])
            if poster in NFC_POSTERS:
                bouts.append(NFC_POSTERS[poster])
    return bouts


def combat_zone(card, html, fetch):
    url = FIGHT_CARDS[COMBAT_ZONE_95][1]
    data = public_schedule_data(BeautifulSoup(html, 'html.parser'), url, fetch)
    if (card['name'] != 'Combat Zone 95' or card['venue'] != 'SNHU Arena'
            or f'"{card["name"]}"' not in data or f'"{card["date"]}T' not in data
            or f'"{card["venue"]}"' not in data or 'state:"NH"' not in data):
        return []
    bouts = []
    for poster, caption in re.findall(r'image:"/images/cz-95/([\w-]+)\.webp",fighters:"([^"]+)"', data):
        bout = CZ_POSTERS.get(poster)
        if bout and caption == f'{bout[0]} vs {bout[1]}':
            bouts.append(bout)
    return bouts


def emerald_queen(card, html):
    """The venue reuses the same page for different editions of The Main Event."""
    soup = BeautifulSoup(html, 'html.parser')
    heading = next((h for h in soup.select('.rich-text h3')
                    if comparable(h.get_text(' ', strip=True)) == 'fight card'), None)
    if not heading or not re.match(r'^WFC\s+202\b', card['name'], re.I) or not re.match(
            r'^Emerald Queen Casino\b', card['venue'], re.I):
        return []
    section = heading.parent
    titles = [h.get_text(' ', strip=True) for h in section.select('h1')]
    if (not any('the main event powered by wfc' in comparable(t) for t in titles)
            or {day for t in titles if (day := day_from_text(t))} != {card['date']}
            or re.search(r'\b(?:cancell?ed|postponed)\b', section.get_text(' ', strip=True), re.I)):
        return []

    bouts = []
    for row in heading.find_next_siblings():
        if row.name in ('hr', 'h1', 'h2', 'h3', 'h4'):
            break
        label = row.find('strong')
        if not label or row.name != 'p':
            return []  # Don't replace a complete lineup with a partially parsed page.
        rules = re.fullmatch(r'(?:(MAIN EVENT|CO-MAIN|BARE KNUCKLE|HEAVYWEIGHT)\s*[-–—]\s*)?'
                             r'(?:(\d{2,3})\s*lbs?\s*[,–—-]\s*)?(\d{1,2})\s*rds?',
                             label.extract().get_text(' ', strip=True), re.I)
        if not rules:
            return []
        names = re.sub(r'\([^()]*\)|["“][^"”]+["”]|\s*-\s*@[\w.]+', '', row.get_text(' ', strip=True))
        pair = named_pair(' '.join(names.split()))
        if not pair:
            return []
        group = (rules[1] or '').upper()
        sport = {'BARE KNUCKLE': 'Bare-knuckle boxing', 'HEAVYWEIGHT': 'Heavyweight boxing'}.get(group, 'Pro boxing')
        weight = f' · {rules[2]} lb' if rules[2] else ''
        bouts.append((*pair, f'{sport} · {rules[3]} rounds{weight}'))
    return bouts


def promoter_lineup(slug, card, fetch):
    """Verify the current listing again before each publication or correction."""
    if card['category'] != ('boxing' if slug == WFC_202 else 'mma') or card['state'] != slug[:2]:
        return None
    url = FIGHT_CARDS[slug][1]

    def read(page):
        return fetch(page, (urlsplit(url).hostname,))[1]

    if slug == BARE_INTENTIONS:
        if not card['name'].startswith('Bare Intentions') or 'DoubleTree by Hilton' not in card['venue']:
            return None
        try:
            bouts = donnybrooke(card, read(url))
        except (OSError, ValueError):
            if urlsplit(card['url']).hostname != 'www.joincombatconnect.com':
                raise
            bouts = combat_connect(card, fetch(card['url'], ('www.joincombatconnect.com',))[1])
    elif slug == WFC_202:
        bouts = emerald_queen(card, read(url))
    elif slug == NFC_195:
        bouts = nfc(card, read(url))
    else:
        bouts = combat_zone(card, read(url), read)

    # A responsive gallery can repeat every image. Reject conflicting opponents.
    unique = list(dict.fromkeys(bouts))
    fighters = {comparable(name) for red, blue, _ in unique for name in (red, blue)}
    if unique and len(fighters) == 2 * len(unique):
        return unique
    raise ValueError('Unverified or conflicting promoter lineup')


def preview_opening(card, bouts):
    """Build the lead only from pairings and divisions still on this fight card."""
    slug = card.get('slug')
    pairs = {(red, blue): details for red, blue, details in bouts}
    if (slug == NFC_195 and card['date'] == '2027-01-22'
            and pairs.get(('Elizabeth Gonzalez', 'Amanda Wellmaker')) == 'NFC flyweight MMA title'):
        title = 'Elizabeth Gonzalez and Amanda Wellmaker Fight for Flyweight Gold at NFC 195'
        paragraphs = [
            'Elizabeth Gonzalez and Amanda Wellmaker will fight for the NFC flyweight championship '
            'on Jan. 22 at Live! at The Battery Atlanta.',
        ]
        flyweights = [f'{red} vs. {blue}' for red, blue, details in bouts if details == 'Flyweight MMA']
        if len(flyweights) == 2:
            paragraphs.append(
                f'NFC has booked {flyweights[0]} and {flyweights[1]} at flyweight.')
        if all(pair in pairs for pair in [('Kris Leach', 'Shayna Scalise'), ('Jaral Bowman', 'Kiara West'),
                                          ('Zach Bjork', 'Davin Melton')]):
            paragraphs.append(
                'Beast Sports Center has three fighters on the card. Kris Leach fights at flyweight, '
                'Davin Melton at bantamweight and Kiara West at featherweight.')
        return title, paragraphs
    if (slug == BARE_INTENTIONS and card['date'] == '2027-01-23'
            and pairs.get(('Brooklyn Gardley', 'David Ebigghausen')) == 'MMA · 185 lb'
            and pairs.get(('Rajai Abdo', 'Connor Shantyrohe')) == 'MMA · 125 lb'):
        return 'Gardley and Ebigghausen Meet at 185 Pounds at Bare Intentions', [
            'Brooklyn Gardley and David Ebigghausen meet at 185 pounds on Jan. 23 in South Burlington. '
            'Rajai Abdo and Connor Shantyrohe fight at 125.',
            'DonnyBrooke also has kickboxing and Muay Thai bouts at the DoubleTree by Hilton.',
            'Doors open at 5 p.m. Eastern. The first fight is scheduled for 6.',
        ]
    if (slug == COMBAT_ZONE_95 and card['date'] == '2027-02-20'
            and pairs.get(('Rosa', 'Pilla')) == 'Pro MMA title · 145 lb'):
        paragraphs = [
            'Rosa and Pilla will fight for the 145-pound title when Combat Zone returns to SNHU Arena '
            'in Manchester on Feb. 20.',
            'Rosa trains at American Combat Gym and Pilla at Gorilla Crew Fitness.',
        ]
        welterweights = [f'{red} vs. {blue}' for red, blue, details in bouts if details == 'Pro MMA · 170 lb']
        if len(welterweights) == 2:
            paragraphs.append(
                f'The two pro welterweight bouts are {welterweights[0]} and {welterweights[1]}.')
        return 'Rosa and Pilla Meet for the Featherweight Title at Combat Zone 95', paragraphs
