"""Editorial coverage and source-verified bout cards for amateur events."""

from amateur_interview_briefs import BATTLE_AT_THE_HIVE_5_BRIEFS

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
        'bouts': [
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
        ],
        'articles': {
            'first-time-fan': {
                'type': 'Card preview',
                'title': 'A First-Time Fan’s Guide to Battle at the Hive 5',
                'summary': 'The Sacramento State card opens with Jayden Allanach vs. Ryan Harwell at 135 lb. It has ten listed matchups, with five different listed bout weights.',
                'body': 'Start with the bout list to find the matchups you want to follow. CAMO’s official card also lists round lengths and links to available fighter profiles.',
            },
        },
    },
}

COVERAGE_BY_CARD_URL = {event['official_url']: slug for slug, event in COVERAGE.items()}
