"""Editorial coverage and source-verified bout cards for amateur events."""

from amateur_interview_briefs import BATTLE_AT_THE_HIVE_5_BRIEFS

# Historical numeric interview URLs used this exact order. Keep it fixed when updating a card.
HIVE_5_ORIGINAL_BOUTS = (
    ('Jayden Allanach', 'Ryan Harwell', 135, None),
    ('Andre Huddleston', 'Ali Hashimi', 160, None),
    ('Jacob Davis', 'Ty Crisp', 170, None),
    ('Viktor Oliver', 'Niko Perez', 170, None),
    ('Carson Lutz', 'Michael Peretti', 155, None),
    ('Colin Phillips', 'Adam Post', 145, None),
    ('Duncan Ness', 'Preston Scharf', 155, None),
    ('Hakob Stepanyan', 'Logan Dias', 135, None),
    ('Josiah Sandoval', 'Jared Hunter', 135, None),
    ('John Parreira', 'Daniel Stonefield', 170, None),
)

LEGACY_INTERVIEW_PAIRS = {
    'battle-at-the-hive-5': tuple(pair for red, blue, _, _ in HIVE_5_ORIGINAL_BOUTS
                                    for pair in ((red, blue), (blue, red))),
}

COVERAGE = {
    'battle-at-the-hive-5': {
        'title': 'Battle at the Hive 5',
        'sport': 'Amateur MMA',
        'date': '2026-12-11',
        'date_label': 'Friday, December 11, 2026',
        'venue': 'The Hornets Nest at Sacramento State, Sacramento',
        'official_url': 'https://camomma.org/events/fxc-battle-at-the-hive-4-muq40uhr',
        'club_title_bout': ('John Parreira', 'Daniel Stonefield'),
        'fighter_briefs': BATTLE_AT_THE_HIVE_5_BRIEFS,
        'bouts': list(HIVE_5_ORIGINAL_BOUTS),
    },
}

COVERAGE_BY_CARD_URL = {event['official_url']: slug for slug, event in COVERAGE.items()}

ARTICLES_BY_EVENT = {
    'battle-at-the-hive-5': {
        'thirty-four-seconds-and-a-belt-on-the-line-at-battle-at-the-hive-5': {
            'type': 'Card preview',
            'published_on': '2026-12-06',
            'title': 'Thirty-Four Seconds and a Belt on the Line at Battle at the Hive 5',
            'poll_pair': ['John Parreira', 'Daniel Stonefield'],
            'summary': (
                'John Parreira needed eight seconds to win the last time he fought at The Nest. On Friday, '
                'December 11, the Turlock fighter returns to Sacramento State for a 170-pound club title bout '
                'against Daniel Stonefield of Kings Beach. If you’re making a snack run at Battle at the Hive 5, '
                'do it before these two walk out.'
            ),
            'body': (
                'Parreira’s two wins in the California Amateur Mixed Martial Arts Organization’s record book '
                'add up to 34 seconds of cage time. In May, he knocked out Bakhtyar Ahmadzai. In August, he '
                'submitted Richard Nguyen in 26 seconds. Nguyen is also the one man on Stonefield’s record who '
                'took him the distance. Stonefield lost that July decision, then won twice by TKO. His November '
                'finish against Miguel Basilio Sebastian took exactly 26 seconds. That makes Stonefield an '
                'interesting test for a man who has yet to hear a second bell in either of his recorded wins.\n\n'
                'Combat U presents the show with A1 Combat and FXC Firepower. Sacramento State launched Combat U '
                'in 2024 with Urijah Faber’s Ultimate Fitness and A1 Combat Sports, giving students a place to '
                'train and compete while earning a degree. Tom Anderson, the promoter listed on the official bout '
                'card, represents Firepower Promotions. By March of this year, the California State Athletic '
                'Commission counted 43 events the company had put on since earning its MMA promoter license in '
                '2021.\n\n'
                'Doors open at 6 p.m. Pacific, with first bell at 7. Sacramento’s Jayden Allanach and Stockton’s '
                'Ryan Harwell open the ten-bout MMA card at 135 pounds. As for the belt, here’s one for the '
                'Hotdog Fighting community board. If Stonefield takes Parreira into round two, does that '
                'change your pick?'
            ),
            'sources': [
                ['Official bout card', 'https://camomma.org/events/fxc-battle-at-the-hive-4-muq40uhr'],
                ['Parreira’s record', 'https://camomma.org/fighters/07f512e7-241f-4e6d-b4cc-761f9ba750d0'],
                ['Stonefield’s record', 'https://camomma.org/fighters/9ea16d7d-f96e-4a79-822c-3268d730b83c'],
                ['Event partners', 'https://www.visitsacramento.com/event/battle-at-the-hive-5/27859/'],
                ['Sacramento State', 'https://www.csus.edu/president/university-communications/media-advisories.html'],
                ['Commission records', 'https://www.dca.ca.gov/csac/meetings/materials/20260309_materials.pdf#page=20'],
                ['Tickets and event details', 'https://www.eventbrite.com/e/sac-state-combat-u-presents-battle-at-the-hive-5-amateur-mma-tickets-2004678982802'],
            ],
        },
        'first-time-fan': {
            'type': 'Card preview',
            'published_on': '2026-12-03',
            'title': 'A First-Time Fan’s Guide to Battle at the Hive 5',
            'summary': 'The Sacramento State card opens with Jayden Allanach vs. Ryan Harwell at 135 lb. It has ten listed matchups, with five different listed bout weights.',
            'body': 'Start with the bout list to find the matchups you want to follow. CAMO’s official card also lists round lengths and links to available fighter profiles.',
        },
    },
}


def event_bout_lineup(event, official):
    curated = []
    for number, (red, blue, weight, story_slug) in enumerate(event.get('bouts', ()), 1):
        details = f'{weight} lb'
        if (red, blue) == event.get('club_title_bout'):
            details += ' · Club title'
        curated.append(dict(number=number, red=red, blue=blue, details=details,
                            anchor=f'bout-{number}', story_slug=story_slug))
    if official is None:
        return curated

    # Keep published interview links tied to the same pairing if the card is reordered.
    links = {frozenset((bout['red'], bout['blue'])): (bout['anchor'], bout['story_slug']) for bout in curated}
    lineup = []
    for bout in official:
        prefix = 'lineup-bout' if curated else 'bout'
        anchor, story = links.get(frozenset((bout['red'], bout['blue'])), (f"{prefix}-{bout['number']}", None))
        lineup.append(dict(bout, anchor=anchor, story_slug=story))
    return lineup
