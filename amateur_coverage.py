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
