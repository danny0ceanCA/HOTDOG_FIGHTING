"""Editorial coverage and the source-verified bout card for the sample event."""

COVERAGE = {
    'battle-at-the-hive-5': {
        'title': 'Battle at the Hive 5',
        'sport': 'Amateur MMA',
        'date': '2026-12-11',
        'date_label': 'Friday, December 11, 2026',
        'venue': 'The Hornets Nest at Sacramento State, Sacramento',
        'official_url': 'https://camomma.org/events/fxc-battle-at-the-hive-4-muq40uhr',
        'bouts': [
            ('Jayden Allanach', 'Ryan Harwell', 135, 'before-the-bell'),
            ('Andre Huddleston', 'Ali Hashimi', 160, None),
            ('Jacob Davis', 'Ty Crisp', 170, None),
            ('Viktor Oliver', 'Niko Perez', 170, None),
            ('Carson Lutz', 'Michael Peretti', 155, None),
            ('Colin Phillips', 'Adam Post', 145, None),
            ('Duncan Ness', 'Preston Scharf', 155, None),
            ('Hakob Stepanyan', 'Logan Dias', 135, None),
            ('Dani Ghazi', 'Daniel Stonefield', 170, None),
            ('Josiah Sandoval', 'Jared Hunter', 135, None),
        ],
        'articles': {
            'before-the-bell': {
                'type': 'Interview',
                'title': 'Before the Bell: Preparing for an Amateur Debut',
                'matchup': 'Jayden Allanach vs. Ryan Harwell',
                'bout_anchor': 'allanach-harwell',
                'summary': 'A proposed pre-fight Q&A with Jayden Allanach about his first training camp and what he hopes to learn from his debut.',
                'prompts': [
                    'What surprised you most about preparing for your first bout?',
                    'What’s one thing your coaches want you to focus on?',
                    'How do you plan to spend the hours before the first bell?',
                ],
            },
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
FEATURED_STORIES = {'mma': ('battle-at-the-hive-5', 'before-the-bell')}
