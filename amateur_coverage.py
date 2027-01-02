"""Editorial coverage and source-verified bout cards for amateur events."""

from amateur_interview_briefs import BATTLE_AT_THE_HIVE_5_BRIEFS
from arizona_cards import CARDS as ARIZONA_CARDS
from mountain_cards import CARDS as MOUNTAIN_CARDS
from northwest_cards import CARDS as NORTHWEST_CARDS
from regional_consolidation import PROMOTER_PAGES
from regional_pilot_cards import CARDS as PILOT_CARDS
from regional_winter_coverage import STORIES as WINTER_COVERAGE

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

LFA_248_BOUTS = (
    ('Davi Costa', 'Mason Hartshorn', 'Vacant LFA flyweight title'),
    ('Shealor Ladd', 'Wildemar Santos', 'Vacant LFA light heavyweight title'),
    ('Brahyam Zurcher', 'Damion Nelson', '150 lb catchweight'),
    ('Roberto Hernandez', 'Chris Mecate', 'Featherweight'),
    ('Yusuf Esembaev', 'Themba Gorimbo', 'Middleweight'),
    ('Charlie Cleveland', 'Luther Egerson III', 'Heavyweight'),
    ('Dzhamal Mavliudov', 'Justice Cochran', 'Lightweight'),
    ('Artur Gadzhikhanov', 'Jacob Wiggins', 'Bantamweight'),
    ('Adrian Lyons-Lopez', 'Trever Devestern', 'Lightweight'),
    ('Sidney Blackwood', 'Hadxian King', 'Middleweight'),
    ('Alberto Romo', 'Michael Jamiyandorj', 'Bantamweight'),
    ('Cat Pantea', 'Zane Corey', 'Featherweight'),
)
LFA_248_CARD_URL = 'https://www.lfa.com/two-titles-and-ufc-hall-of-famer-cub-swanson-at-lfa-248-in-las-vegas/'
XFC_55_CARD_URL = ('https://www.globenewswire.com/news-release/2026/12/02/3413888/0/en/'
                   'xfc-55-features-killer-fight-card-big-finish-to-the-year.html')


def archived_bouts(*results):
    return [dict(number=number, red=winner, blue=opponent, details='', result=f'{winner} won by {method}')
            for number, (winner, opponent, method) in enumerate(results, 1)]

COVERAGE = {
    **ARIZONA_CARDS, **MOUNTAIN_CARDS, **NORTHWEST_CARDS, **PILOT_CARDS,
    'az-pbc-benavidez-cieslak-2026-12-05': {
        'state': 'az', 'category': 'boxing', 'sport': 'Pro Boxing',
        'title': 'PBC Fight Night: Benavidez vs. Cieslak', 'date': '2026-12-05',
        'venue': 'Desert Diamond Arena, Glendale, AZ',
        'official_url': 'https://www.premierboxingchampions.com/events/391735',
        'source': 'Premier Boxing Champions fight results',
        'lineup_sources': [
            ('Arizona Department of Gaming event listing',
             'https://gaming.az.gov/events/boxing-event-desert-diamond-arena-glendale-az-5'),
        ],
        'lineup_note': 'Selected results from the Glendale card.',
        'bouts': [],
        'archived_lineup': archived_bouts(
            ('David Benavidez', 'Michał Cieślak', 'TKO in round 3'),
            ('Vergil Ortiz Jr.', 'Brian Mendoza', 'majority decision'),
            ('Elijah Garcia', 'Thomas O’Toole', 'TKO in round 5'),
        ),
    },
    'boxing-931820': {
        'state': 'az', 'category': 'boxing', 'sport': 'Amateur Boxing',
        'title': 'Rise of the Warriors', 'date': '2027-02-13',
        'venue': 'NFL YET College Prep Academy, Phoenix, AZ',
        'official_url': 'https://usaboxing.webpoint.us/wp15/Events2/ViewEvt-wp.php?EventID=931820',
        'source': 'USA Boxing event listing',
        'bouts': [],
    },
    'nv-lfa-248': {
        'state': 'nv', 'title': 'LFA 248: Costa vs. Hartshorn', 'category': 'mma',
        'sport': 'Pro MMA', 'date': '2026-12-18',
        'venue': 'Pearl Theater at Palms Casino Resort, Las Vegas, NV',
        'details': 'Pro MMA · Prelims 4:30 p.m. Pacific · Main card 6 p.m.',
        'starts_at': '2026-12-18T16:30:00-08:00',
        'official_url': LFA_248_CARD_URL, 'source': 'Official LFA fight card',
        'tapology_url': 'https://www.tapology.com/fightcenter/events/149716-lfa-248-las-vegas',
        'source_checked_on': '2026-12-08', 'verification': 'Commission permit request listed',
        'lineup_sources': [('Nevada Athletic Commission agenda',
                            'https://www.boxing.nv.gov/siteassets/schedule/26-agendas/07-29-26-AG.pdf#page=2')],
        'bouts': [],
        'promoter_bouts': [
            dict(red=red, blue=blue, details=details, research=True) for red, blue, details in LFA_248_BOUTS
        ],
    },
    'nv-operation-knockout-15': {
        'state': 'nv', 'title': 'Operation Knockout: Round 15', 'sport': 'Amateur MMA',
        'date': '2026-11-07', 'venue': 'SAHARA Las Vegas, Las Vegas, NV',
        'details': 'Amateur MMA charity card',
        'official_url': 'https://combatreg.com/events/Operation-Knockout-15:31410f74-d834-476c-83e3-bd0e27eef9f7',
        'source': 'Combat Registry bout card',
        'lineup_note': 'The results below cover the seven completed bouts.',
        'lineup_sources': [
            ('Tuff-N-Uff event replay', 'https://www.youtube.com/watch?v=z1i4e1C40Oo'),
            ('Sherdog fight results', 'https://www.sherdog.com/events/TuffNUff-Round-15-Operation-Knockout-114966'),
        ],
        'bouts': [],
        'archived_lineup': archived_bouts(
            ('Micah Arakawa', 'Emil Mammadov', 'unanimous decision'),
            ('Joshua Andrade', 'Donte Eagle Boy', 'TKO in round 1'),
            ('Arsen Gogokhia', 'Deondre Ishman', 'unanimous decision'),
            ('Javier Reyes', 'Jack Evans', 'TKO in round 2'),
            ('Carlos Corona', 'Avery Anthony', 'unanimous decision'),
            ('Kekoa Canullo', 'Ezekiel Ayala', 'TKO in round 2'),
            ('Manny Salazar', 'Izech Felise', 'TKO in round 1'),
        ),
    },
    'nv-mma-f5ce6675e65e7cb0d571': {
        'state': 'nv', 'title': 'Borroka Presents XFC 55', 'category': 'mma', 'sport': 'Pro MMA',
        'date': '2026-12-17', 'venue': 'Sam’s Town Live, Las Vegas, NV',
        'official_url': XFC_55_CARD_URL, 'source': 'Official XFC fight card',
        'details': 'Pro MMA · Main card on UFC Fight Pass · Prelims on XFC’s YouTube channel',
        'tapology_url': 'https://www.tapology.com/fightcenter/events/150786-borroka-presents-xfc-54',
        'lineup_note': 'This is the promoter’s December 2 announcement. Some opponents differ on Tapology and are awaiting reconfirmation.',
        'research_holds': [('Chris Ocon', 'Jose Ortega'), ('Eric Beck', 'Gavin Rice'), ('Michael Zahn', 'Viliami Kulu')],
        'source_checked_on': '2026-12-08', 'verification': 'Commission permit request listed',
        'lineup_sources': [('Nevada Athletic Commission agenda',
                            'https://www.boxing.nv.gov/siteassets/events/10-21-26-ag.pdf#page=1')],
        'bouts': [],
        'promoter_bouts': [
            dict(red=red, blue=blue, details=details, research=True) for red, blue, details in (
                ('Abe Alsaghir', 'Jacob Rosales', 'Main event · Lightweight (155 lb)'),
                ('Anthony DiLemme', 'Matt Jones', 'Co-main event · Featherweight (145 lb)'),
                ('Alex Bringas', 'Kauã Fernandes', 'Main card · Bantamweight (135 lb)'),
                ('Annabel Kelly', 'Kayla Stricker', 'Main card · Women’s strawweight (115 lb)'),
                ('Jake Babian', 'Tsogookhuu Amarsanaa', 'Main card · Welterweight (170 lb)'),
                ('Chris Ocon', 'Jose Ortega', 'Main card · Bantamweight (135 lb)'),
                ('Mervin Miller', 'Anthony Guarascio', 'Main card · Heavyweight (265 lb)'),
                ('Eric Beck', 'Gavin Rice', 'Prelim · Welterweight (170 lb)'),
                ('Michael Zahn', 'Viliami Kulu', 'Prelim · Heavyweight (265 lb)'),
                ('Sebastian Mordecai', 'Anwar Naser', 'Prelim · Welterweight (170 lb)'),
            )
        ],
    },
    'nv-mma-d62e51e891167fb456df': {
        'state': 'nv', 'title': 'Tuff-N-Uff 159: Fazil vs. Simón', 'category': 'mma', 'sport': 'Pro-am MMA',
        'date': '2026-12-04', 'venue': 'The Theater at Virgin Hotels Las Vegas, Las Vegas, NV',
        'official_url': 'https://tuffnuff.com/event/tuff-n-uff-159-fazil-vs-simon/',
        'source': 'Tuff-N-Uff fight results', 'bouts': [],
        'archived_lineup': archived_bouts(
            ('Cliff Haas', 'Didier Kalundo', 'unanimous decision'),
            ('Imran Mohammadi', 'Edgar Lopez', 'submission in round 1'),
            ('Montrell Glover', 'Omar Russa', 'unanimous decision'),
            ('Riley Helt', 'Chasen Stephen', 'submission in round 2'),
            ('Matthew Malka', 'Lance Evans', 'technical submission in round 1'),
            ('Daqwon Hopper', 'Taylor Johnson', 'TKO in round 2'),
            ('Ricky Mamone', 'Batraz Sabanov', 'TKO in round 2'),
            ('Zane Finley', 'Jasiah Kamakele', 'split decision'),
            ('Gavin Rice', 'Miguel Suazo', 'submission in round 2'),
            ('Mykola Plazynskyi', 'Arcangelo Oliveira', 'unanimous decision'),
            ('Nikita Kulshin', 'Troy Green', 'unanimous decision'),
            ('Namo Fazil', 'John Simón', 'TKO in round 2'),
        ),
    },
    'nv-mma-1290ff7dfe1b8677440f': {
        'state': 'nv', 'title': 'Tuff-N-Uff 158: Morales vs. Lacerda', 'category': 'mma', 'sport': 'Pro-am MMA',
        'date': '2026-10-24', 'venue': 'Pearl Theater at Palms Casino Resort, Las Vegas, NV',
        'official_url': 'https://www.boxing.nv.gov/siteassets/results2/2026-results/10-24-26_mma_redacted.pdf',
        'source': 'Nevada Athletic Commission results', 'bouts': [],
        'lineup_sources': [
            ('Combat Registry bout card', 'https://combatreg.com/events/Tuff-N-Uff-158:6d8560ed-40d2-4b47-a4b3-13401e0c20ed'),
            ('Sherdog fight results', 'https://www.sherdog.com/events/TuffNUff-TuffNUff-158-114831'),
        ],
        'lineup_note': 'The commission report covers six professional bouts. The other results are cross-checked against the Combat Registry card and Sherdog.',
        'archived_lineup': archived_bouts(
            ('Atley Anderson', 'Jordan Palomino', 'unanimous decision'),
            ('Jacob Yancey', 'Joe-Xahn Rapoza', 'submission in round 2'),
            ('Gabriel Moreno', 'Sawyer Lee Smith', 'split decision'),
            ('Daqwon Hopper', 'Austin Peters', 'submission in round 2'),
            ('Carolina Massot', 'Hannah Silva', 'TKO in round 1'),
            ('Brittney Victoria Grizzelle', 'Katharina Lehner', 'unanimous decision'),
            ('Tyler Brennan', 'Chad Box', 'TKO in round 1'),
            ('Spartak Mikayelyan', 'Montrel James', 'TKO in round 1'),
            ('Noah Kiszka', 'Owen Robinett', 'unanimous decision'),
            ('David Goldenberg', 'Jonell Kimbrough', 'TKO in round 1'),
            ('Vince Morales', 'Daniel Lacerda', 'TKO in round 1'),
        ),
    },
    'boxing-860643': {
        'state': 'nv', 'title': 'End of Year Fight Festivus', 'sport': 'Amateur Boxing',
        'date': '2026-12-11', 'end_date': '2026-12-12',
        'venue': 'HyperX Arena at Luxor, Las Vegas, NV', 'details': 'Novice and open tournament',
        'official_url': 'https://usaboxing.webpoint.us/wp15/Events2/ViewEvt-wp.php?EventID=860643',
        'source': 'USA Boxing event listing',
        'bouts': [],
    },
    'boxing-931481': {
        'state': 'nv', 'title': 'José Banales 3rd Annual', 'sport': 'Amateur Boxing',
        'date': '2027-01-23', 'end_date': '2027-01-24',
        'venue': 'Center Ring Boxing 2, Las Vegas, NV',
        'official_url': 'https://usaboxing.webpoint.us/wp15/Events2/ViewEvt-wp.php?EventID=931481',
        'source': 'USA Boxing event listing',
        'bouts': [],
    },
    'mma-559-fights-129-l1828': {
        'title': '559 Fights 129',
        'sport': 'Amateur MMA',
        'date': '2026-12-06',
        'venue': 'Eagle Mountain Casino, Porterville, CA',
        'official_url': 'https://camomma.org/events/559-fights-129-l1828',
        'bouts': [],
        'tapology_url': 'https://www.tapology.com/fightcenter/events/149632-559-fights-129',
        'pro_results_url': 'https://combatreg.com/events/559-Fights-129-Avalos-vs-Garcia:3c2db98f-3f66-43d6-9571-fb9c6e39d591',
        'pro_results': [
            ('Cruz Garcia Gonzalez', 'Christian Avalos', 'KO · Round 1, 0:17 · Lightweight title'),
            ('Joshua Simpson', 'Tony Cortez', 'Unanimous decision · Featherweight title'),
            ('Kyle Clark', 'Robert Barrios', 'TKO · Round 1, 1:15 · Heavyweight title'),
            ('Gabi McComb', 'Gabriela Aviña', 'Armbar submission · Round 1'),
            ('Adrian Lee', 'Antonio Vasquez', 'KO · Round 1, 0:31'),
            ('Hamzeh Trad', 'Abraham Del Toro', 'Rear-naked choke · Round 2, 4:15'),
            ('Roman Guillen', 'Trevon Stubbs Ashley', 'Split decision'),
            ('Jackson Henson', 'Michael Santiago', 'D’Arce choke · Round 1, 1:42'),
            ('Brandon Betancourt', 'Demetri Clendinen', 'Unanimous decision'),
        ],
        'archived_lineup': [
            dict(number=1, red='Terry Robinson', blue='Julian Medrano', details='135 lbs · 3 × 2:00',
                 result='Listed as canceled by Tapology'),
            dict(number=2, red='Nathan Goodman', blue='Jacob Hernandez', details='185 lbs · 3 × 2:00',
                 result='Nathan Goodman won by split decision'),
            dict(number=3, red='Damien Iapichino', blue='Julian Alvarado', details='165 lbs · 3 × 2:00',
                 result='Listed as canceled by Tapology'),
            dict(number=4, red='Lorenzo Quintana', blue='Joshiah Godinez', details='125 lbs · 3 × 2:00',
                 result='Lorenzo Quintana won by unanimous decision'),
            dict(number=5, red='Gavin Garcia', blue='Robert Baez', details='135 lbs · 3 × 2:00',
                 result='Gavin Garcia won by unanimous decision'),
        ],
    },
    'battle-at-the-hive-5': {
        'title': 'Battle at the Hive 5',
        'sport': 'Amateur MMA',
        'date': '2026-12-11',
        'date_label': 'Friday, December 11, 2026',
        'venue': 'The Hornets Nest at Sacramento State, Sacramento',
        'official_url': 'https://camomma.org/events/fxc-battle-at-the-hive-4-muq40uhr',
        'tapology_url': 'https://www.tapology.com/fightcenter/events/150613-combat-u-batle-at-the-hive-5',
        'lineup_note': 'Official results for all 10 bouts, in CAMO’s bout order.',
        'lineup_final': True,
        'archived_lineup': [
            dict(number=1, red='Ryan Harwell', blue='Jayden Allanach',
                 details='135 lbs · 3 × 2:00', result='Ryan Harwell won by Unanimous Decision · Round 3, 2:00'),
            dict(number=2, red='Andre Huddleston', blue='Ali Hashimi',
                 details='160 lbs · 3 × 2:00', result='Andre Huddleston won by Unanimous Decision · Round 3, 2:00'),
            dict(number=3, red='Viktor Oliver', blue='Niko Perez',
                 details='170 lbs · 3 × 2:00', result='Niko Perez won by TKO · Round 1, 1:46'),
            dict(number=4, red='Jacob Davis', blue='Ty Crisp',
                 details='170 lbs · 3 × 2:00', result='Jacob Davis won by Unanimous Decision · Round 3, 2:00'),
            dict(number=5, red='Ciaran Kemptner', blue='Preston Scharf',
                 details='155 lbs · 3 × 2:00', result='Preston Scharf won by TKO · Round 1, 0:39'),
            dict(number=6, red='Carson Lutz', blue='Michael Peretti',
                 details='155 lbs · 3 × 2:00', result='Michael Peretti won by TKO · Round 1, 1:21'),
            dict(number=7, red='Colin Phillips', blue='Adrian Gonzalez Madrigal',
                 details='145 lbs · 3 × 2:00', result='Colin Phillips won by TKO · Round 1, 0:35'),
            dict(number=8, red='Hakob Stepanyan', blue='Logan Dias',
                 details='135 lbs · 3 × 3:00', result='Hakob Stepanyan won by Split Decision · Round 3, 3:00'),
            dict(number=9, red='Josiah Sandoval', blue='Jared Hunter',
                 details='135 lbs · 3 × 2:00', result='Josiah Sandoval won by Unanimous Decision · Round 3, 2:00'),
            dict(number=10, red='John Parreira', blue='Daniel Stonefield',
                 details='170 lbs · 3 × 3:00', result='John Parreira won by TKO · Round 2, 0:45'),
        ],
        'fighter_briefs': BATTLE_AT_THE_HIVE_5_BRIEFS,
        'bouts': list(HIVE_5_ORIGINAL_BOUTS),
    },
    'mma-unf-37-mv5sus8m': {
        'title': 'UNF 37',
        'sport': 'Amateur MMA',
        'date': '2026-12-19',
        'date_label': 'Saturday, December 19, 2026',
        'venue': 'Burbank Marriott, Burbank, CA',
        'official_url': 'https://camomma.org/events/unf-37-mv5sus8m',
        'tapology_url': 'https://www.tapology.com/fightcenter/events/149634-unf-37',
        'bouts': [],
        'promoter_bouts': [
            dict(red='Sergio Perez', blue='Patrick Becker', details='Grappling match',
                 source='Bash Boxing event listing', url='https://www.bashboxing.com/unf-37/'),
        ],
    },
    'mma-ssp-mma-l1919': {
        'title': 'SSP MMA',
        'sport': 'Amateur MMA',
        'date': '2026-12-12',
        'venue': 'The Compound by Dirt Dog, Commerce, CA',
        'official_url': 'https://camomma.org/events/ssp-mma-l1919',
        'bouts': [],
    },
    'boxing-930710': {
        'title': '2026 California State Silver Gloves Championships',
        'sport': 'Amateur Boxing',
        'date': '2026-12-19',
        'end_date': '2026-12-20',
        'venue': 'The Rock Boxing Club, Carson, CA',
        'official_url': 'https://usaboxing.webpoint.us/wp15/Events2/ViewEvt-wp.php?EventID=930710',
        'bouts': [],
    },
    'mma-559-fights-130-mun6f9ok': {
        'title': '559 Fights 130',
        'sport': 'Amateur MMA',
        'date': '2027-01-08',
        'date_label': 'Friday, January 8, 2027',
        'venue': 'Visalia Convention Center, Visalia, CA',
        'official_url': 'https://camomma.org/events/559-fights-130-mun6f9ok',
        'tapology_url': 'https://www.tapology.com/fightcenter/events/150614-559-fights-130',
        'lineup_sources': [
            ('Combat Registry listing',
             'https://combatreg.com/events/559-Fights-130-Perez-vs-Arroyo:399dcc25-39ab-44ee-baba-4e1d02354e5e'),
        ],
        'bouts': [],
    },
    'mma-fxc-mma-mw5k3ndt': {
        'title': 'FXC MMA',
        'sport': 'Amateur MMA',
        'date': '2027-01-23',
        'date_label': 'Saturday, January 23, 2027',
        'venue': 'Hard Rock Live, Wheatland, CA',
        'official_url': 'https://camomma.org/events/fxc-mma-mw5k3ndt',
        'tapology_url': 'https://www.tapology.com/fightcenter/events/150615-fxc',
        'bouts': [],
        'promoter_bouts': [
            dict(red='Ernie Juarez', blue='Tsvetomir Todorov',
                 details='Pro main event · Featherweight title', research=True,
                 red_fighter=dict(record='10–4', url='https://a1combat.com/Fighters'),
                 blue_fighter=dict(record='4–0', url='https://www.fightmatrix.com/fighter-profile/Tsvetomir%20Todorov/212481/'),
                 source='FXC event announcement', url='https://fxc.show/events/6a9db06d39edb467480dc89b'),
        ],
    },
}

# These reviewed promoter pages and the corresponding commission roster
# represent the same show. Keep the promoter metadata even without a DB row.
for primary, alternate in PROMOTER_PAGES.items():
    COVERAGE[primary] = dict(COVERAGE.pop(alternate), lineup_note='')

COVERAGE_BY_CARD_URL = {event['official_url']: slug for slug, event in COVERAGE.items()}

ARTICLES_BY_EVENT = {
    'registry-d9c1b196-dac2-4b6e-85e7-1c17605ba787': {
        'jahliel-palmer-gladius-51-flyweight-title': {
            'published_at': '2026-12-22T18:38:19+00:00',
            'published_on': '2026-12-22',
            'type': 'Event recap',
            'title': 'Jahliel Palmer Takes the Gladius Flyweight Belt Back to Utica',
            'summary': (
                'Palmer beat Dalton English in the Savona main event. Now the next Gladius challenger has '
                'someone to chase.'
            ),
            'body': (
                'A fight card at a bison ranch could have sold itself on the setting. At Gladius Fights 51 '
                'in Savona, the headline belonged to a flyweight from Utica. WETM’s fight-night report had '
                'Jahliel Palmer beating Dalton English for the Gladius flyweight title on Dec. 19.\n\n'
                'Gladius brought MMA and kickboxing to Mud Creek Bison Ranch, where it had staged its 50th '
                'show earlier in the year. Palmer and English had the main-event spot this time. On a '
                'night built around fighters and gyms from the area, Palmer was the one who left with the '
                'flyweight belt.\n\n'
                'This is where the next Gladius booking gets interesting. A champion from Utica gives the '
                'promotion a reason to bring in a flyweight from another part of upstate New York. The '
                'other possibility is that English gets a chance to run it back if the promotion thinks '
                'the fight merits a return. Either would give the next card a story fans already know.\n\n'
                'The first interview question for Palmer is simple. Does he want a defense close to the '
                'fans who saw him win in Savona, or is he looking for the opportunity that takes him '
                'farther from home? There’s room on a regional champion’s schedule for both, and the first '
                'choice will tell us plenty.'
            ),
        },
    },
    'va-event-d5cae428b5850dd6f6': {
        'kineil-perez-shawn-donley-cagezilla-94-knockout': {
            'published_at': '2026-12-22T18:38:19+00:00',
            'published_on': '2026-12-22',
            'type': 'Event recap',
            'title': 'Kineil Perez Landed the Punch CageZilla Wanted Fans to See Again',
            'summary': (
                'Perez knocked out Shawn Donley in Manassas. The replay gives CageZilla a name to build on '
                'heading into its February return.'
            ),
            'body': (
                'CageZilla put Kineil Perez’s finish from its Dec. 19 show back in front of fans for a '
                'reason. The promotion’s clip shows Perez landing the right hand that knocked out Shawn '
                'Donley at the Salisbury Center in Manassas. You can see the whole reason to watch it '
                'again in that one exchange.\n\n'
                'Perez was on an undercard that gave CageZilla several finishes to show off. Mohamed Hawa '
                'stopped Charles Denniston, and Stephen McGinley got the stoppage over Cameron Kersey in '
                'the opener. Perez’s is the finish that could earn him a few more people looking for his '
                'name the next time a poster goes up.\n\n'
                'CageZilla is scheduled to return to the Salisbury Center on Feb. 27. Nothing in the '
                'December result puts Perez on that card. If he does turn around for February, though, '
                'there’s a natural test for the matchmaker. Give him someone with a history of going the '
                'distance and see whether he can find the same opening later in a fight.\n\n'
                'The venue already has a date on the calendar. A clean knockout on the last show gives '
                'people a reason to check the lineup when it drops.'
            ),
        },
    },
    'registry-22c0d9e4-7b63-484d-9f07-c76691e64627': {
        'christmas-chaos-three-stoppages-iowa-next': {
            'published_at': '2026-12-22T18:38:19+00:00',
            'published_on': '2026-12-22',
            'type': 'Event recap',
            'title': 'Three Stoppages Worth Remembering From Christmas Chaos',
            'summary': (
                'Brandon Williamson, Luke Musich, and John Barach won in three different rounds on Iowa’s '
                'Dec. 19 card.'
            ),
            'body': (
                'The Christmas Chaos results give you three different reasons to watch the next '
                'AFC/Brutaal card. Brandon Williamson was done in the first. Luke Musich needed the '
                'second. John Barach got his finish in the third.\n\n'
                'Williamson stopped Graham Godsey at 2:10 of Round 1. Musich stopped Ryan Muller at 2:08 '
                'of the second. Barach finished Aung Myint Tun at 1:35 of the third. Those are three '
                'distinct wins from one night, and they give the promotion three fighters it can bring '
                'back without having to sell them the same way.\n\n'
                'Williamson is the one to watch if his next opponent gets him out of the opening round. '
                'With Musich, the interview question is what he changed after the first. Barach’s result '
                'makes a longer fight appealing because he still found a finish once he had been in there '
                'for two full rounds. There’s a good post-fight conversation in each of those wins.\n\n'
                'Cyrus Mathes also went the distance to beat Jimmy Padilla by unanimous decision. There’s '
                'enough on this card to build the next one around more than a single winner. The next '
                'round of matchmaking will show which of these December results the promotion wants fans '
                'to remember.'
            ),
        },
    },
    'registry-f2221833-0b0e-46f1-b441-e2e73d0eee00': {
        'two-beston-fights-define-the-fight-belcourt': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Two Bestons Have Their Own Fights on the Belcourt Card',
            'summary': (
                'Trenton Beston and Larry Beston are booked against different opponents at Define the '
                'Fight III.'
            ),
            'body': (
                'Edward Lavallie against Thomas Eagle is the advertised matchup for Define the Fight III. '
                'There are two other names to mark on the Jan. 9 card at Sky Dancer Casino and Resort: '
                'Trenton Beston faces Wikus Rust, while Larry Beston is paired with Josh Lafountain.\n\n'
                'The lineup also lists Ed Lavallie Jr. against Taras Fisun, a separate booking from the '
                'Lavallie–Eagle fight. Read the first names when you look up the card. Between those '
                'matchups and Seathan Amyotte against Aidan Labado, the public bill gives Belcourt fans '
                'more people to follow than the two names at the top of the event listing.'
            ),
        },
    },
    'registry-4c40957b-b74e-468b-9381-30000515bed0': {
        'bluefield-main-stage-john-dustin-christon-bush': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Christon Bush Has a Bluefield Date Before His Knoxville Booking',
            'summary': (
                'Main Stage MMA lists Bush against John Dustin at the Brushfork Armory on Jan. 9.'
            ),
            'body': (
                'Christon Bush has two bookings on the calendar this winter. Main Stage MMA lists him '
                'against John Dustin on Jan. 9 at Brushfork Armory in Bluefield. On March 5, Aries has '
                'him scheduled to face Jadin Jones in Knoxville. The West Virginia fight comes almost two '
                'months first.\n\n'
                'Dustin and Bush are on the same card as Alex Patton versus Brandon Morton and Harley '
                'Jennings versus Dakota Casey. For anyone following Bush into the spring, Bluefield is '
                'the fight to watch first. The bookings give him two different opponents in two different '
                'promotions, so there’s a chance for his next result to change how the March matchup '
                'looks.'
            ),
        },
    },
    'registry-67089f96-8bb9-4924-86c2-e7673821ce23': {
        'isaiah-benjamin-wfc-201-cedar-rapids': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Isaiah Benjamin Has Two Midwest Bookings Three Weeks Apart',
            'summary': (
                'WFC lists Benjamin against Andres Lugo on Jan. 16 in Cedar Rapids.'
            ),
            'body': (
                'Before Isaiah Benjamin gets to his scheduled February fight with Hazen Rice in '
                'Wisconsin, there’s a stop in Cedar Rapids. WFC 201 lists Benjamin opposite Andres Lugo '
                'on Jan. 16 at Cedar Crossing Casino. The two dates are three weeks apart.\n\n'
                'The Iowa card also lists Liam Aunan against Jessy Ebrecht and Sam Norris against Austin '
                'Peterson. Benjamin’s schedule is the one worth tracking across both promotions. How the '
                'Lugo fight goes could change the story heading into DeForest. For Cedar Rapids fans, the '
                'immediate question is what Lugo can make him deal with on the first of those two dates.'
            ),
        },
    },
    'registry-b891adbf-c2ec-42f2-8384-a89e0383dd4b': {
        'fusion-20-years-billings-two-willis-bookings': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Fusion’s 20th Anniversary Card Has Two Willis Matchups',
            'summary': (
                'Corey Willis and Haiden Willis have separate bookings at First Interstate Arena in '
                'Billings.'
            ),
            'body': (
                'Houston Alexander against Corey Willis is the matchup on the marquee. Look down the card '
                'for Fusion Fight League’s Jan. 16 anniversary show in Billings and you’ll see another '
                'Willis: Haiden is listed against Traevon Kroger. Bryant Acheson versus Zach Calmus and '
                'Maria Henderson versus Katie Perez are also on the published bill.\n\n'
                'The show is a celebration of 20 years for the Montana promotion. At First Interstate '
                'Arena, the Alexander fight puts a familiar name at the top of the bill. The other Willis '
                'matchup is a good reminder to check the full lineup before you decide which bout will '
                'get you in your seat.'
            ),
        },
    },
    'registry-fc750c6e-7b1d-4ce3-97ce-6b51656e778c': {
        'legends-newark-boxing-mma-back-to-back': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Legends Gives Newark Two Fight Nights in Two Days',
            'summary': (
                'Boxing comes first at Cherry Valley, then the Jan. 16 MMA card that lists Brayden Benson '
                'and Zack Cunningham.'
            ),
            'body': (
                'Legends Fight Series is using Newark’s Cherry Valley Event Center for back-to-back '
                'shows. Friday, Jan. 15 is boxing. Saturday is MMA, with Brayden Benson against Zack '
                'Cunningham among the published pairings. Both nights are at the same venue, so the '
                'biggest change between them is what the fighters can do once the action starts.\n\n'
                'The Saturday show is billed as New Year’s Resolution. For fans who usually come to '
                'Cherry Valley for boxing, Benson and Cunningham are one matchup to follow when the '
                'promotion switches sports. Their fight is listed at welterweight over three rounds. It’s '
                'the clearest starting point if Saturday is the night you’re going.'
            ),
        },
    },
    'registry-48177c37-6fab-4613-88dc-d371d5d7f6e0': {
        'geoff-neal-chris-curtis-dallas-welterweights': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Geoff Neal and Chris Curtis Give Dallas a Welterweight Fight of Its Own',
            'summary': (
                'The two veterans are listed on the Dallas card headlined by Yair Rodríguez and Steve '
                'Garcia.'
            ),
            'body': (
                'Yair Rodríguez and Steve Garcia are the names on the Dallas marquee, but Geoff Neal '
                'against Chris Curtis is the matchup I’d get to American Airlines Center in time for on '
                'Jan. 16. Neal has fought across the upper end of the UFC welterweight division, while '
                'Curtis has spent much of his UFC run at middleweight. The listed matchup brings them '
                'together at 170.\n\n'
                'That weight is part of what makes it worth watching. Neal has years of UFC rounds at '
                'welterweight. Curtis brings a lot of rounds of his own, just at a different weight for '
                'much of that run. Watch who looks more comfortable setting the pace after the first set '
                'of exchanges. The answer is a better read on the fight than either man’s résumé alone.'
            ),
        },
    },
    'fightertix-2777': {
        'ford-wilkins-285-tcb-hollywood-hits-vii': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Start With the 285-Pound Fight on TCB’s Tunica Bill',
            'summary': (
                'Noah Ford and Aaron Wilkins are on a mixed card that also lists two bantamweight bouts.'
            ),
            'body': (
                'Noah Ford and Aaron Wilkins are booked at 285 pounds for TCB’s Jan. 23 show at Hollywood '
                'Casino in Tunica. The same lineup lists Gannon Hayes versus Nehemiah Cruz and Ashton '
                'King versus Dalton Pugh at 135. That’s a 150-pound difference in booked weights across '
                'one night.\n\n'
                'Hollywood Hits VII is advertised as a mix of MMA, boxing and Muay Thai. Ford and Wilkins '
                'are listed in MMA, so treat their fight as its own matchup amid the changes in rules '
                'between bouts. Julian Heard against Aaron Smith at 170 is another MMA pairing on the '
                'same bill.'
            ),
        },
    },
    'registry-521c1fc5-0aa6-4264-8565-be5de0776a64': {
        'sabatini-oliveira-featherweights-apex-january': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Pat Sabatini and Vinicius Oliveira Get a Featherweight Meeting at the Apex',
            'summary': (
                'The styles are a reason to tune in before Bonfim and Brady on Jan. 23.'
            ),
            'body': (
                'Pat Sabatini and Vinicius Oliveira are listed at featherweight for the Jan. 23 UFC card '
                'at the Apex. Oliveira has spent his UFC run to this point fighting at bantamweight. '
                'Sabatini already knows the featherweight division and has made grappling central to his '
                'UFC wins.\n\n'
                'The early minutes should tell you something. Does Oliveira find room to settle into his '
                'striking, or does Sabatini turn the fight into a contest at close range? Gabriel Bonfim '
                'and Sean Brady have the headline. Sabatini and Oliveira give the Las Vegas card another '
                'matchup with a clear question before either fighter takes a step.'
            ),
        },
    },
    'wi-commission-5f36995953e0202d6c': {
        'zidek-verburgt-polanco-watson-wristlock-oshkosh': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Two Lightweight Bouts Are on Wristlock’s Oshkosh Card',
            'summary': (
                'Jimmy Zidek meets Derek Verburgt, and Raylee Polanco is paired with Robert Watson III.'
            ),
            'body': (
                'The first place I’d look on Wristlock Combat Series’ Jan. 23 card is the lightweight '
                'division. Jimmy Zidek draws Derek Verburgt. Raylee Polanco is listed against Robert '
                'Watson III. Both matchups are scheduled for three rounds at the Sunnyview Expo Center in '
                'Oshkosh.\n\n'
                'Cyrus Smith against Kyle Weber is another pairing on the same bill. The two lightweight '
                'fights stand out because they let you watch the same division twice in one room. If one '
                'is decided in a scramble and the other on the scorecards, you get two very different '
                'pictures of what three rounds at the same weight can look like.'
            ),
        },
    },
    'registry-2fe0ed49-ad0b-400f-b743-845724236346': {
        'kilmer-salamov-middleweight-fury-128-houston': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Sam Kilmer Gets Another Spotlight Fight at Fury 128',
            'summary': (
                'The middleweight meets Alan Salamov on Jan. 24 at Imagen Venues.'
            ),
            'body': (
                'Sam Kilmer has already had his name on a Fury marquee. His fight against Mansher Khera '
                'headlined Fury 112, and Khera won that night. Kilmer has another prominent assignment at '
                'Imagen Venues on Jan. 24 against Alan Salamov. Fury has promoted the matchup alongside '
                'Nicholas Piccininni versus Colton Loud.\n\n'
                'The middleweight booking is a reason to get into the Houston card before the flyweight '
                'headliner. Fury has experience putting Kilmer up against a meaningful opponent at the '
                'top of a show. This time Salamov is the man who gets to see what Kilmer has brought back '
                'from that experience.'
            ),
        },
    },
    'ca-fight-club-oc-2026-12-10': {
        'jordan-fuentes-first-round-body-shot-fight-club-oc': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Event recap',
            'title': 'Jordan Fuentes Closed Fight Club OC With a First-Round Body Shot',
            'summary': (
                'The Fresno flyweight beat Erick Nogueda Araujo in Costa Mesa to move to 9–0.'
            ),
            'body': (
                'Jordan Fuentes was booked for six rounds against Erick Nogueda Araujo at Fight Club OC '
                'on Dec. 10. He needed one. A body shot ended the fight at The Hangar in Costa Mesa and '
                'moved the Fresno flyweight to 9–0.\n\n'
                'Fuentes had two knockouts in his first eight professional wins. This was his third, and '
                'it came on a night when the announced bill moved between boxing and MMA. The clearest '
                'result to take away from the show was the last one. A flyweight who had done most of his '
                'winning over the distance got out of there inside a round.'
            ),
        },
    },
    'registry-3eebcc45-1f68-4cbd-956d-fd2e88544551': {
        'kluthe-ramos-familiar-faces-violence-fight-league-lincoln': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Feature',
            'title': 'The Fighters Violence Fight League Keeps Bringing Back to Lincoln',
            'summary': (
                'Garrett Kluthe and Jamie Ramos give the Winter Season card some history at The Complex.'
            ),
            'body': (
                'Garrett Kluthe was on the bill at Violence Fight League’s fifth show in Lincoln, and '
                'Jamie Ramos was back for the sixth. Both turned up again on the Dec. 12 Winter Season '
                'card, with Kluthe booked against Angelo Bonilla and Ramos against Wilmer Lopez. All '
                'three shows were listed at The Complex.\n\n'
                'That continuity matters for a local promotion. A fighter’s name can disappear into the '
                'long list on a first card, then become one someone remembers when the next poster comes '
                'out. Kluthe and Ramos have reached that point in Lincoln. Their Winter Season bookings '
                'are worth noting even while the final results are still unavailable.'
            ),
        },
    },
    'registry-690c698a-f62f-49af-b12c-bc2579278587': {
        'brian-weng-karate-brooklyn-holiday-havoc': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Feature',
            'title': 'Brian Weng Brought 12 Years of Karate Into His MMA Apprenticeship',
            'summary': (
                'The Brooklyn MMA fighter was listed against Dillon Illerbrun at Extreme Cage Fighting’s '
                'Holiday Havoc.'
            ),
            'body': (
                'Before Brian Weng took an amateur MMA bout, he spent 12 years in karate. He told Fight '
                'Talk ahead of Holiday Havoc that his first MMA fight ended in a first-round stoppage in '
                'his favor and his second ended in a split-decision loss. A quick win gave him an early '
                'taste of what his striking could do. The loss gave him a full fight against someone who '
                'wanted to keep him tied up.\n\n'
                'Weng trains at Brooklyn MMA. He said he lets his team look at opponents while he '
                'concentrates on training and takes the coaches’ advice into camp. Extreme Cage Fighting '
                'listed him against Dillon Illerbrun for Dec. 12 at Amazura in Queens. The bout result is '
                'still unconfirmed. Weng’s account of his first two fights offers some context for anyone '
                'following his move from karate tournaments to regional MMA.'
            ),
        },
        'amazura-extreme-cage-fighting-61-queens': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Feature',
            'title': 'Holiday Havoc Added Another Night to Amazura’s Fight History',
            'summary': (
                'Extreme Cage Fighting has been putting on shows in Queens since its early years. Its '
                '61st card went back to Jamaica.'
            ),
            'body': (
                'Extreme Cage Fighting used to put up a cage in the Melrose Ballroom in Astoria. The '
                'promotion was founded by Christian DeFiris in 2014, and its seventh show returned to '
                'that Queens venue the following year. By the time ECF reached No. 61, Holiday Havoc was '
                'billed at another room in the same borough: Amazura in Jamaica.\n\n'
                'The nightclub has hosted more than one promoter’s idea of what a fight show should look '
                'like. New York Fight Exchange was putting on cards there a decade ago. ECF’s 2026 '
                'Holiday Havoc listing put Brian Weng and Dillon Illerbrun on a bill that also named '
                'Fares Baachaoui against Giorgi Kankava. Results for those bouts are still unconfirmed. '
                'What’s clear is that the address remains on the local fight calendar, long after the '
                'early Queens shows that helped give it that reputation.'
            ),
        },
    },
    'nv-mma-1290ff7dfe1b8677440f': {
        'massot-grizzelle-women-tuff-n-uff-158': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Event recap',
            'title': 'Two Women’s Bouts, Two Kinds of Wins at Tuff-N-Uff 158',
            'summary': (
                'Carolina Massot stopped Hannah Silva. Brittney Victoria Grizzelle went the distance with '
                'Katharina Lehner.'
            ),
            'body': (
                'Carolina Massot and Brittney Victoria Grizzelle won on consecutive bouts at the Pearl on '
                'Oct. 24, and the wins looked different on the score sheet. Massot stopped Hannah Silva '
                'in the first round. Grizzelle went all three with Katharina Lehner and won a unanimous '
                'decision.\n\n'
                'Vince Morales’ 63-second main-event finish was the quickest story to take out of '
                'Tuff-N-Uff 158. The two women’s results are worth going back for. Massot finished the '
                'job before the first break. Grizzelle had to go out for every round and got all three '
                'judges in the end.'
            ),
        },
        'vince-morales-63-seconds-tuff-n-uff-158': {
            'published_at': '2026-12-17T18:57:59+00:00',
            'published_on': '2026-12-17',
            'type': 'Event recap',
            'title': 'Vince Morales Needed 63 Seconds to End His Losing Streak',
            'summary': (
                'The UFC veteran stopped Daniel Lacerda in the first round of their Las Vegas main event.'
            ),
            'body': (
                'Vince Morales had lost four in a row when he walked out to face Daniel Lacerda at the '
                'Pearl. The next fight on his record lasted barely a minute. Morales stopped Lacerda with '
                'punches at 1:03 of the opening round of Tuff-N-Uff 158 on Oct. 24, a quick end to a '
                'bantamweight main event between two UFC veterans.\n\n'
                'The last two fights on the card lasted a combined two minutes and 24 seconds. David '
                'Goldenberg had already beaten Jonell Kimbrough by first-round doctor stoppage at 1:21. '
                'Morales came out next and needed even less time. For a fighter who had lost his previous '
                'three UFC appearances by decision, this one ended before the first round had properly '
                'settled in.'
            ),
        },
    },
    'nv-operation-knockout-15': {
        'manny-salazar-28-seconds-operation-knockout-15': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Event recap',
            'title': 'Manny Salazar Closed Operation Knockout in 28 Seconds',
            'summary': (
                'Salazar stopped Izech Felise in the first round of the Las Vegas card’s final bout.'
            ),
            'body': (
                'The last fight at Operation Knockout 15 took less than half a minute. Manny Salazar '
                'stopped Izech Felise with punches 28 seconds into the first round on Nov. 7 at the '
                'Sahara in Las Vegas.\n\n'
                'It was the second first-round TKO on the card. Joshua Andrade had already stopped Donte '
                'Eagle Boy at 1:14 of their catchweight bout. There were three unanimous decisions in '
                'between the finishes on the bill. Salazar’s result closed the show in a hurry after the '
                'crowd had already seen Micah Arakawa, Arsen Gogokhia and Carlos Corona go the full '
                'scheduled distance for their wins.'
            ),
        },
        'canullo-arakawa-operation-knockout-15-recap': {
            'published_at': '2026-12-17T18:57:59+00:00',
            'published_on': '2026-12-17',
            'type': 'Event recap',
            'title': 'Kekoa Canullo Finishes in the Second at Operation Knockout 15',
            'summary': (
                'Canullo stopped Ezekiel Ayala on a Las Vegas card that also saw Micah Arakawa win on all '
                'three scorecards.'
            ),
            'body': (
                'Kekoa Canullo took the second round out of the judges’ hands at the Sahara. He stopped '
                'Ezekiel Ayala with punches at 1:30 of that round at Operation Knockout 15 on Nov. 7. It was '
                'the last of the card’s two second-round stoppages, following Javier Reyes’ doctor-stoppage '
                'win over Jack Evans at the end of round two.\n\n'
                'Earlier, Micah Arakawa went the distance against Emil Mammadov and won a unanimous '
                'decision. Joshua Andrade needed just 1:14 to stop Donte Eagle Boy. The seven-fight '
                'Tuff-N-Uff card had room for both kinds of nights: a win built over every round and one '
                'that was decided before the first was halfway through.'
            ),
        },
    },
    'nv-mma-d62e51e891167fb456df': {
        'malka-mohammadi-first-round-submissions-tuff-n-uff-159': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Event recap',
            'title': 'Malka and Mohammadi Made an Early Case at Tuff-N-Uff 159',
            'summary': (
                'Two first-round submission results stood out before the Las Vegas main event.'
            ),
            'body': (
                'Matthew Malka and Imran Mohammadi both got first-round wins before Namo Fazil and John '
                'Simón closed Tuff-N-Uff 159. On the Dec. 4 card at Virgin Hotels Las Vegas, Malka beat '
                'Lance Evans by technical submission. Mohammadi submitted Edgar Lopez.\n\n'
                'Those were two of the early results to go back and watch if the only fight you saw was '
                'the main event. Riley Helt and Gavin Rice also won by submission, both in the second '
                'round. There’s enough there for a good rewatch of the fights that took place before the '
                'headliners came out.'
            ),
        },
        'fazil-stops-simon-kulshin-stays-unbeaten-tuff-n-uff-159': {
            'published_at': '2026-12-17T18:57:59+00:00',
            'published_on': '2026-12-17',
            'type': 'Event recap',
            'title': 'Namo Fazil Finishes John Simón as Nikita Kulshin Stays Unbeaten',
            'summary': (
                'The last two fights at Tuff-N-Uff 159 ended with a second-round stoppage and a unanimous '
                'decision.'
            ),
            'body': (
                'Namo Fazil closed Tuff-N-Uff 159 with a second-round TKO over John Simón on Dec. 4 at '
                'Virgin Hotels Las Vegas. It was a welterweight main event and Fazil’s 11th professional '
                'win. By then the crowd had already seen Riley Helt, Daqwon Hopper and Ricky Mamone all win '
                'by second-round stoppage.\n\n'
                'The lightweight co-main had a different finish. Nikita Kulshin went the distance with Troy '
                'Green and took a unanimous decision to stay unbeaten. Fazil’s finish was the last moment of '
                'the night, but Kulshin’s win is worth remembering when the promotion books its next '
                'lightweight card. He left Las Vegas with his unbeaten record intact after a full night’s '
                'work.'
            ),
        },
    },
    'ne-commission-dynasty-combat-sports-6': {
        'lavalais-white-ralston-dynasty-debut': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Kayla Lavalais Starts Her MMA Record in Ralston',
            'summary': (
                'Lavalais is listed for her debut against Mia White at Dynasty’s New Year’s Knockouts.'
            ),
            'body': (
                'Mia White has one amateur MMA bout on the record. Kayla Lavalais is listed for her '
                'debut. When they meet Jan. 15 in Ralston, both will be looking for a first win, and '
                'they’ll do it on the same Dynasty Combat Sports card that has six-fight amateur Dakota '
                'Brown facing Keenan Schmidt.\n\n'
                'The first fight can look different from either corner. White already knows what it feels '
                'like to go through a full fight week and walk out for an amateur MMA bout. For Lavalais, '
                'that’s part of the assignment at Liberty First Credit Union Arena. Put their fight next '
                'to Brown–Schmidt on the same bill and you get two glimpses of how quickly experience '
                'starts to add up.'
            ),
        },
        'keenan-schmidt-dakota-brown-new-years-knockouts': {
            'published_at': '2026-12-17T18:57:59+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Keenan Schmidt Gets a More Experienced Opponent in Dakota Brown',
            'summary': (
                'The 2–0 amateur meets Brown in the amateur main event of Dynasty’s Jan. 15 show in Ralston.'
            ),
            'body': (
                'Keenan Schmidt has won his first two amateur fights. For his third, he gets Dakota Brown, '
                'who has already fought six times and won four. The pair are booked as the amateur main '
                'event of Dynasty Combat Sports’ New Year’s Knockouts card on Jan. 15 at Liberty First '
                'Credit Union Arena in Ralston.\n\n'
                'Schmidt represents Premier Combat Center. Brown comes from Precision Combat Sports. Brown '
                'has already had to come back from defeats and get his hand raised again. Schmidt is still '
                'building his record two fights in. The same card lists Kayla Lavalais against Mia White, a '
                'matchup at the other end of the experience scale. That’s a debut and an amateur main event '
                'on the same bill, two different ends of the road through a regional card.'
            ),
        },
    },
    'boxing-932474': {
        'alvarez-jimenez-belleville-showdown': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Michele Alvarez and Ariel Jimenez Have a Slot on Belleville’s January Card',
            'summary': (
                'The two are listed for the Team Raposa and The Fundz Camp show at Legacy Boxing Club.'
            ),
            'body': (
                'Michele Alvarez and Ariel Jimenez are one of five published pairings for Showdown in the '
                'Ville on Jan. 16. They’ll be part of a club show at Legacy Boxing Club in Belleville, '
                'where Team Raposa and The Fundz Camp have advertised a 6 p.m. first bout.\n\n'
                'Mason Vassor against Muraad Green and Elijah Hamilton against King Whaley are also '
                'listed. If you’ve been following the McQueen bookings, Alvarez and Jimenez give you a '
                'separate pairing to look for at the same club. The announced card gives each of those '
                'bouts its own place on the January schedule.'
            ),
        },
        'mcqueen-brothers-showdown-in-the-ville-belleville': {
            'published_at': '2026-12-17T18:57:59+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Two McQueens on the Same Belleville Boxing Card',
            'summary': (
                'Noah and Jayden McQueen appear in separate matchups at Legacy Boxing Club on Jan. 16.'
            ),
            'body': (
                'Noah McQueen is listed against Isaac Sanchez. Jayden McQueen is booked opposite Jermey '
                'Genao. Both bouts are on the Jan. 16 card at Legacy Boxing Club in Belleville. Team Raposa '
                'and The Fundz Camp are putting on Showdown in the Ville on Jan. 16, with the first bout '
                'advertised for 6 p.m.\n\n'
                'Mason Vassor against Muraad Green and Michele Alvarez against Ariel Jimenez are also among '
                'the published pairings. One reason to get there early is that the card gives you several '
                'names to follow in one room instead of a single featured bout to wait for. Noah’s next '
                'published pairing is already on the calendar, against Ari Jackson in Stroudsburg in '
                'February.'
            ),
        },
    },
    'mma-unf-38-mwtn8ry0': {
        'rios-granado-bantamweights-unf-38-commerce': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Jordys Rios Puts a 2–0 Record Up Against Jason Granado',
            'summary': (
                'UNF 38 has an unbeaten bantamweight matchup to watch below the Vardanian–Watters fight.'
            ),
            'body': (
                'Jordys Rios has won his first two amateur bouts. Jason Granado has been in one more '
                'fight and brings a 1–2 record into their Jan. 29 meeting at Commerce Casino. UNF lists '
                'them at 135 pounds for three two-minute rounds.\n\n'
                'Rios is from Los Angeles, and Granado comes from Redlands. If you’re heading to Commerce '
                'for the longer featherweight bout between Khachik Vardanian and Eladio Watters, don’t '
                'miss this one. The bantamweights have three fewer minutes to make their case. One close '
                'round can have an outsized say in what a fight that short looks like on the cards.'
            ),
        },
        'vardanian-watters-featherweight-unf-38-commerce': {
            'published_at': '2026-12-17T18:57:59+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Khachik Vardanian’s 4–0 Record Has a Date With Eladio Watters',
            'summary': (
                'Watters has won three straight heading into their featherweight bout at Commerce Casino.'
            ),
            'body': (
                'Khachik Vardanian is 4–0, and the man booked to meet him at UNF 38 has won his last three '
                'fights three different ways. Eladio Watters stopped Khadar Hassan, submitted Steven Rios '
                'and took a unanimous decision over Joseph Deacon. Vardanian and Watters meet at 145 pounds '
                'on Jan. 29 at Commerce Casino.\n\n'
                'Their booking stands out even on the part of the card that’s already public. The '
                'featherweights are scheduled for three three-minute rounds. The other three announced '
                'fights are booked for two-minute rounds, including Jason Granado against unbeaten '
                'bantamweight Jordys Rios. Watters’ two first-round finishes show what he can do with a '
                'short window. Against Vardanian, he’ll have more time if the fight calls for it.'
            ),
        },
    },
    'registry-466b776f-215c-44e6-856f-7e0b36b45763': {
        'jeremiah-martin-kameron-bush-nextgen-cffc-gary': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Jeremiah Martin Gets a Fellow Prospect on CFFC’s Indiana Debut',
            'summary': (
                'The unbeaten amateur meets Kameron Bush in a NextGen featherweight bout.'
            ),
            'body': (
                'The two women’s title fights will get most of the attention at CFFC 164. There’s an '
                'early pairing on Jan. 29 in Gary that belongs on the same watch list. Jeremiah Martin, '
                '3–0, meets 3–1 Kameron Bush at featherweight in a CFFC NextGen bout.\n\n'
                'Martin and Bush have won the same number of amateur fights. Bush has one more bout on '
                'his record and has already had to deal with a defeat. That’s a fair amount of common '
                'ground for two developing fighters making the trip to Hard Rock Casino Northern Indiana. '
                'Watch the two title fights for what’s at stake now. Martin and Bush are fighting for '
                'what might come later.'
            ),
        },
        'matsuda-maner-two-title-fights-cffc-164-gary': {
            'published_at': '2026-12-17T18:57:59+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'CFFC’s Indiana Debut Puts Two Women’s Belts on the Line',
            'summary': (
                'Arisa Matsuda defends against unbeaten Charlsey Maner, and Adriana Schregen meets Kate '
                'Bacik for a vacant belt.'
            ),
            'body': (
                'Arisa Matsuda’s first CFFC strawweight title defense comes against a fighter who’s never '
                'lost as a pro. Matsuda is 8–1 and has competed twice on Road to UFC. Charlsey Maner is 3–0 '
                'and will make her Cage Fury debut in the main event on Jan. 29 at Hard Rock Casino Northern '
                'Indiana in Gary.\n\n'
                'The co-feature gives the card a second championship fight and two more promotional '
                'newcomers. Adriana Schregen, 6–2, meets Kate Bacik, 9–3, for the vacant flyweight belt '
                'previously held by Fatima Kline. CFFC has never held a show in Indiana. Its first trip '
                'gives Gary one champion trying to hold her place and two contenders fighting to inherit a '
                'belt that has already sent a champion on to the UFC.'
            ),
        },
    },
    'fightertix-2779': {
        'howard-stokes-light-heavyweights-clash-at-coosa': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Howard and Stokes Give Gadsden a Fight at 205',
            'summary': (
                'The light heavyweights are on the Jan. 30 card alongside Morrison and Chernyavskiy’s '
                'lightweight title bout.'
            ),
            'body': (
                'Johnathon Howard and Jayden Stokes meet at light heavyweight on the Jan. 30 Clash at the '
                'Coosa 5 card. The Venue at Coosa Landing already has a lightweight title fight booked '
                'between John Morrison and Denis Chernyavskiy. Howard and Stokes give people going to '
                'Gadsden another bout to mark as soon as they sit down.\n\n'
                'Watch the contrast in weight jumps across the announced MMA matches. Anthony Flores and '
                'Keith McGraw are booked at 170, Morrison and Chernyavskiy are at 155, and Howard and '
                'Stokes are at 205. Even without a full bout order yet, the show has more to offer than '
                'one division or one kind of matchup.'
            ),
        },
        'morrison-chernyavskiy-lightweight-title-clash-coosa-5': {
            'published_at': '2026-12-17T18:57:59+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'John Morrison and Denis Chernyavskiy Get the Belt Fight in Gadsden',
            'summary': (
                'Clash at the Coosa 5 has a 155-pound MMA title bout on its Jan. 30 card.'
            ),
            'body': (
                'The fight to circle at Clash at the Coosa 5 is John Morrison against Denis Chernyavskiy. '
                'Blue Collar Fight Promotions has booked them for the 155-pound MMA title on Jan. 30 at The '
                'Venue at Coosa Landing in Gadsden. It’s the clearest set of stakes on a bill that spans '
                'several weight classes.\n\n'
                'Johnathon Howard and Jayden Stokes meet at 205 pounds, while Anthony Flores and Keith '
                'McGraw are booked at 170. That’s a 50-pound swing between the lightweight title fight and '
                'the light heavyweight bout. If you’re going for the belt fight, the earlier matchups give '
                'you a reason to get to Coosa Landing before Morrison and Chernyavskiy walk out.'
            ),
        },
    },
    'mma-fxc-mma-mw5jtd29': {
        'peyton-hatten-46-second-debut-pleasanton': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Peyton Hatten Gets His Second MMA Fight After a 46-Second Debut',
            'summary': (
                'Hatten stopped Juan Garcia in Santa Cruz. Noah Lauser-Jones is next at FXC in '
                'Pleasanton.'
            ),
            'body': (
                'Peyton Hatten’s first amateur fight lasted 46 seconds. The Salinas fighter stopped Juan '
                'Garcia at New Money Fight Club in Santa Cruz in November. At the Alameda County '
                'Fairgrounds on Jan. 30, Hatten is booked to face Noah Lauser-Jones in his second outing.\n\n'
                'Hatten fought at 235 pounds that night and is listed at 230 for Pleasanton. More '
                'interesting than the five-pound difference is what we still haven’t seen from him in '
                'MMA. He took care of the first assignment inside a minute. Lauser-Jones gets the first '
                'chance to make him work beyond that.'
            ),
        },
        'lauser-jones-hatten-230-fxc-pleasanton': {
            'published_at': '2026-12-17T18:57:59+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'FXC Books a 230-Pound Matchup for Its Pleasanton Card',
            'summary': (
                'Salinas’ Peyton Hatten and Suisun’s Noah Lauser-Jones have the first published pairing for '
                'Jan. 30.'
            ),
            'body': (
                'Peyton Hatten and Noah Lauser-Jones have an unusual booked limit of 230 pounds. That’s the '
                'booked weight for their Jan. 30 fight at the Alameda County Fairgrounds in Pleasanton. '
                'Hatten, from Salinas, goes in 1–0. Lauser-Jones, from Suisun, is looking for his first '
                'amateur win.\n\n'
                'They’re scheduled for three two-minute rounds. There’s little room to spend a whole round '
                'feeling things out when the entire fight can be over in six minutes. For now, this is the '
                'only pairing on the public card, which makes it the first matchup Pleasanton fans can put a '
                'name to.'
            ),
        },
    },
    'mma-knockout-promotions-mwpj3trw': {
        'okaguchi-hambardzumyan-flyweights-mayan': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Flyweights Keisuke Okaguchi and Erik Hambardzumyan Get the Mayan Slot',
            'summary': (
                'The Jan. 30 Los Angeles card gives Okaguchi a first recorded amateur MMA booking.'
            ),
            'body': (
                'Keisuke Okaguchi is listed at 0–0 and Erik Hambardzumyan at 0–1. When they meet at the '
                'Mayan Theatre on Jan. 30, one will come away with a first recorded amateur MMA win if '
                'the bout produces a winner.\n\n'
                'Their flyweight bout is the lightest pairing currently on the Knockout Promotions card. '
                'It’s booked for three two-minute rounds. Hambardzumyan already has one amateur fight '
                'behind him. Okaguchi comes in without a bout on the record. The first bell will give '
                'both a chance to find out how much that one night of experience is worth.'
            ),
        },
        'long-beach-three-fighters-knockout-promotions-mayan': {
            'published_at': '2026-12-17T18:57:59+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Three Long Beach Fighters Are Booked for the Mayan',
            'summary': (
                'Jesus Vaal, Ralph Crane and Jake Lieckfelt have three different assignments on Jan. 30 in '
                'Los Angeles.'
            ),
            'body': (
                'Three fighters from Long Beach are already on the board for Knockout Promotions’ Jan. 30 '
                'show at the Mayan Theatre. Jesus Vaal draws 1–0 Mikayel Tigranyan at 130 pounds. Ralph '
                'Crane and Hannibal Olmos come in with no recorded amateur bouts between them and meet at '
                '160. At 185, Jake Lieckfelt brings a 2–1 record into a fight with 1–0 Jonathon Marquez.\n\n'
                'Lieckfelt and Marquez are the pairing to watch if you want to see what a second win could '
                'mean for an unbeaten amateur. Marquez has one outing behind him and is fighting someone '
                'who’s already had to come back from a loss. The fourth announced pairing is at the other '
                'end of the scale, with Keisuke Okaguchi and Erik Hambardzumyan booked at 125 pounds.'
            ),
        },
    },
    'in-commission-ff50c0d0c0f6a86dc2': {
        'parker-williams-heavyweights-total-fight-challenge': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'CJ Parker Is Back on a Total Fight Challenge Bill',
            'summary': (
                'Parker meets Nicholas Williams at heavyweight when the promotion returns to Hammond.'
            ),
            'body': (
                'CJ Parker has fought for Total Fight Challenge before. He’s back on its Jan. 30 card at '
                'Hammond Civic Center, this time paired with Nicholas Williams in a three-round '
                'heavyweight bout. Parker is also listed by American Fight Promotions as its amateur '
                'heavyweight champion.\n\n'
                'The Hammond booking adds a second thread to watch beyond Parker. Marlon Vinson, who '
                'appeared on the same older Total Fight Challenge card as Parker, is listed against '
                'Daniel McGill at featherweight. Familiar names bring people back to the building. '
                'Different opponents give those people something new to watch when they get there.'
            ),
        },
        'total-fight-challenge-hammond-civic-center-return': {
            'published_at': '2026-12-17T18:57:59+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Total Fight Challenge Brings a New Card to a Familiar Hammond Room',
            'summary': (
                'Alex Sandoval Jr. vs. Roger Artrip is among the published bouts for Jan. 30 at the Hammond '
                'Civic Center.'
            ),
            'body': (
                'Total Fight Challenge has been putting fights in the Hammond Civic Center since its early '
                'shows. The promotion is back in the same building Jan. 30 with a pro-am bill that already '
                'lists Alex Sandoval Jr. against Roger Artrip, Joey Chacon against Tomas Villanueva, and '
                'Daniel McGill against Marlon Vinson.\n\n'
                'There’s another reason for Northwest Indiana fight fans to pay attention to Hammond that '
                'weekend. Cage Fury’s Indiana debut takes place in nearby Gary the night before. One '
                'promotion is making a first trip to the state. The other is going back to a building where '
                'it has roots. If you’re coming to Hammond, the published bouts give you some names to look '
                'for on a card that’s still taking shape.'
            ),
        },
    },
    'registry-8e54cc41-f4f3-4ce3-a810-dfd5d8306d49': {
        'grimard-barrett-featherweight-cage-titans-fenway': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Nathaniel Grimard and Max Barrett Share the Fenway Bill',
            'summary': (
                'Their three-round featherweight fight adds another matchup to Cage Titans’ Boston '
                'return.'
            ),
            'body': (
                'Cage Titans’ Revolution II has a five-round bantamweight fight between Andrew Valdina '
                'and Daeri Alderman. Another bout to mark on the Jan. 30 MGM Music Hall card is Nathaniel '
                'Grimard against Max Barrett at featherweight. Grimard and Barrett are booked for three '
                'rounds.\n\n'
                'It’s a tighter assignment than the five-round booking that gets much of the attention. '
                'The card also lists Lesther Alvarado against Drew Arpin at featherweight. For fans '
                'heading to Fenway, those are two looks at the same weight class in one night, under the '
                'same three-round limits and with four different fighters.'
            ),
        },
        'valdina-alderman-five-rounds-cage-titans-fenway': {
            'published_at': '2026-12-17T18:57:59+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Five Rounds Are Booked for Valdina and Alderman at Fenway',
            'summary': (
                'Cage Titans returns to the MGM Music Hall on Jan. 30 with a five-round bantamweight bout on '
                'the bill.'
            ),
            'body': (
                'Cage Titans built its name in Plymouth before taking a show to Fenway. On Jan. 30 it comes '
                'back to the MGM Music Hall, and Andrew Valdina against Daeri Alderman is listed for five '
                'rounds at bantamweight. Valdina was part of the bill when Cage Titans first took the '
                'Revolution name to Boston. He’s back on the second one with a different opponent and two '
                'more rounds available than in a standard three-round booking.\n\n'
                'Nathan Andrews and Joseph Giannetti are also listed against one another. Giannetti was '
                'booked in a boxing bout on the first Revolution card, so his name on the return gives '
                'longtime Cage Titans fans another thread to follow. The venue is the same. The matchups '
                'have moved on.'
            ),
        },
    },
    'registry-4dcdb222-d94b-44d3-9e3a-801034565213': {
        'heavyweights-johnson-caldwell-tahlequah': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Aiden Johnson and Justice Caldwell Get the Heavyweight Spot in Tahlequah',
            'summary': (
                'Their three-round bout stands out by weight on the Shattered Spectrum card.'
            ),
            'body': (
                'John Stokes and Brendan Choat have the five-round billing at Shattered Spectrum’s Jan. '
                '30 show. The heavyweight assignment belongs to Aiden Johnson and Justice Caldwell, who '
                'are booked for three rounds at Cherokee Casino in Tahlequah.\n\n'
                'There are featherweight bouts between Zachary Walker and Steven Shenold and between '
                'Carlos Perez and Kalias Lynch on the same card. Those are three fights on the same bill '
                'with the same number of scheduled rounds. If you’re looking for the card’s bout above '
                'light heavyweight, Johnson and Caldwell are the two names on the published list.'
            ),
        },
        'stokes-choat-five-rounds-tahlequah-shattered-spectrum': {
            'published_at': '2026-12-17T18:57:59+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'John Stokes and Brendan Choat Get Five Rounds in Tahlequah',
            'summary': (
                'Their middleweight bout stands apart on the announced Shattered Spectrum card.'
            ),
            'body': (
                'Of the matchups already listed for Shattered Spectrum’s Jan. 30 show at Cherokee Casino in '
                'Tahlequah, John Stokes and Brendan Choat are the ones with five rounds on the schedule. The '
                'middleweight bout has two more rounds available than the announced pairings between Alan '
                'Dodson and Joshua Thomas at lightweight and Ayden Torres and Vernon Flowers at '
                'bantamweight.\n\n'
                'Over three rounds, giving one away can leave a fighter needing both of the others. A '
                'five-round booking gives Stokes and Choat room to adjust after an early setback, and it '
                'raises a different question if nobody gets a finish. The fight could still be up for grabs '
                'when the rest of the card’s bouts would already be over.'
            ),
        },
    },
    'registry-83468c32-2b99-429a-ab8c-f47129ef8f2a': {
        'marinette-war-in-woods-early-card-catchweight': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'An Early Catchweight Bout Opens the Picture for War in the Woods 3',
            'summary': (
                'Frisinger and Horkman are listed for three rounds at the Marinette Rec Center.'
            ),
            'body': (
                'Kaleb Frisinger against Zane Horkman is listed as an early preliminary bout for Inner '
                'Strength’s Jan. 30 card in Marinette. The pairing is at a catchweight and is scheduled '
                'for three rounds. That gives the show its first public matchup without settling what the '
                'top of the bill will look like.\n\n'
                'At the 2024 War in the Woods show, the same room saw Caleb Posey submit Mason Lind and '
                'Angelo Barron stop Shane Schiff before the main event. The prelims are the part of a '
                'small regional show where you can get acquainted with the next set of local fighters. '
                'Frisinger and Horkman are the first names to mark this time.'
            ),
        },
        'frisinger-horkman-war-in-the-woods-marinette': {
            'published_at': '2026-12-17T18:57:59+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Frisinger and Horkman Give Marinette Its First Look at War in the Woods 3',
            'summary': (
                'The Jan. 30 card at the Marinette Rec Center has its first named matchup.'
            ),
            'body': (
                'The last War in the Woods at the Marinette Rec Center ended with Antonio Orlando stopping '
                'Morgan Miskovich in the first round. Inner Strength is bringing the series back to the same '
                'building on Jan. 30. The first pairing announced for the new card is Kaleb Frisinger '
                'against Zane Horkman.\n\n'
                'Frisinger and Horkman are listed for three rounds at a catchweight on the early portion of '
                'the bill. That puts them in a different spot from Orlando and Miskovich, who closed the '
                'last show. If you’re headed to the rec center, this is one matchup to be in your seat for '
                'early.'
            ),
        },
    },
    'registry-e56d2848-3113-4822-88ae-cab3f0a8d46c': {
        'gordillo-first-air-station-card-yuma-fight-league': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'When a Marine Headlined Yuma Fight League’s First Air Station Card',
            'summary': (
                'The May main event gives the promotion’s Feb. 5 return a bit of history.'
            ),
            'body': (
                'Max Gordillo fought in front of fellow Marines when Yuma Fight League first staged a '
                'card at MCAS Yuma. The active-duty Marine stopped Miroslav Jocz at 2:41 of round one. '
                'Earlier, Jaydon Aguilar took a unanimous decision over Ezekial Breuninger to improve to '
                '4–0.\n\n'
                'That May card was private, for Marines and their families. The promotion’s second air '
                'station event is on the calendar for Feb. 5, with Dakota Durham against Kailinh Hanna '
                'the first complete pairing to surface. Gordillo’s win shows what made the first card '
                'particular to that building. The next event gives YFL another chance to put a card in '
                'front of the community that hosted it.'
            ),
        },
        'durham-hanna-yuma-fight-league-mcas': {
            'published_at': '2026-12-17T18:57:59+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Kailinh Hanna Has a February Date at MCAS Yuma',
            'summary': (
                'Hanna, who won by second-round TKO in October, is booked against Dakota Durham on Feb. 5.'
            ),
            'body': (
                'Kailinh Hanna stopped Brielle Bivens with strikes at 1:39 of the second round in October. '
                'The next booking is against Dakota Durham on Feb. 5 at Marine Corps Air Station Yuma. It’s '
                'the first complete pairing on the public card for Yuma Fight League’s second numbered show '
                'at the air station.\n\n'
                'The promotion held its first MCAS Yuma show in May, with Miroslav Jocz and Max Gordillo on '
                'the bill. This time, Hanna is one of the first names fans have to go on. There’s no full '
                'lineup yet, but the last outing gives people a fight to look up while they wait for the '
                'rest of the card.'
            ),
        },
    },
    'fightertix-2783': {
        'circleville-pickaway-american-fight-promotions-season-opener': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'AFP Opens Its New Season Back at the Pickaway Event Center',
            'summary': (
                'AFP 11 gives the Ohio promotion a familiar venue and Slagle–Castaneda on the published '
                'card.'
            ),
            'body': (
                'American Fight Promotions will open its 2027 schedule at the Pickaway Event Center, the '
                'same Circleville venue it used for AFP 10 in December. The Feb. 6 return has Jeremiah '
                'Slagle against Ronald Castaneda listed at 170 pounds.\n\n'
                'AFP held its 2026 finale in Circleville on Dec. 5. The February card makes Pickaway the '
                'bookend between seasons, with less than two months between the last bell of one year and '
                'the first card of the next. Slagle represents Grove City BJJ & MMA, while Castaneda '
                'enters as a name people who follow the promotion’s championship listings will already '
                'recognize.'
            ),
        },
        'slagle-castaneda-welterweight-afp-11-circleville': {
            'published_at': '2026-12-17T18:57:59+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Ronald Castaneda Has a Welterweight Date at AFP 11',
            'summary': (
                'The promotion lists Castaneda as its amateur middleweight champion. He’s booked against '
                'Jeremiah Slagle at 170.'
            ),
            'body': (
                'American Fight Promotions lists Ronald Castaneda as its amateur middleweight champion. His '
                'assignment at the Pickaway Event Center is at 170 pounds. Castaneda is booked against '
                'Jeremiah Slagle on Feb. 6 in Circleville, giving AFP’s first show of 2027 a matchup with '
                'one of its own titleholders at a lower weight.\n\n'
                'AFP lists Castaneda at 6–1, and Slagle represents Grove City BJJ & MMA. The booking is '
                'listed at welterweight without a title designation. For Slagle, it’s a chance to get a win '
                'over a fighter who already has a belt in the promotion. For Castaneda, it’s a chance to '
                'carry that form into a different division.'
            ),
        },
    },
    'registry-a58bee4b-7f52-473b-a489-9f963cd1093f': {
        'jay-curry-moziah-clark-chosen-few-deforest': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Jay Curry Draws Moziah Clark on Chosen Few’s DeForest Card',
            'summary': (
                'The February matchup follows Curry’s appearance in an Inner Strength flyweight title '
                'fight.'
            ),
            'body': (
                'Jay Curry fought for a flyweight title on Inner Strength’s Legends of the Bay card in '
                'May. James Moreno won by second-round submission. Curry’s next listed assignment on the '
                'Wisconsin calendar is against Moziah Clark at Chosen Few 30 on Feb. 6, booked at a '
                'catchweight.\n\n'
                'Hazen Rice against Isaiah Benjamin is one of the featherweight bouts on the same bill, '
                'but Curry’s fight is an early reason to follow DeForest in its own right. The last time '
                'he fought for a belt, the fight was over before the last round. Against Clark, he gets a '
                'new opponent and a chance to put a different result next to his name in Wisconsin.'
            ),
        },
        'hazen-rice-isaiah-benjamin-chosen-few-30': {
            'published_at': '2026-12-17T18:57:59+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Hazen Rice Returns to Chosen Few After a First-Round Finish',
            'summary': (
                'Rice submitted Pernevlon Sheppard in October. Isaiah Benjamin is next at Chosen Few 30.'
            ),
            'body': (
                'Hazen Rice needed just over two minutes to submit Pernevlon Sheppard at Chosen Few 29 in '
                'October. He’s back on the promotion’s next numbered card, this time against Isaiah Benjamin '
                'in a featherweight bout. Chosen Few 30 is scheduled for Feb. 6 at Legacy 20 Arena in '
                'DeForest.\n\n'
                'It’s easy to remember a quick finish and forget how little of the winner’s game it lets you '
                'see. Rice put away Sheppard at 2:05 of the first round. Benjamin will get his own chance to '
                'find out what Rice looks like if that early opportunity never comes. The announced bill '
                'also includes Moziah Clark against Jay Curry and Nickalus Moe against Moises Dominguez.'
            ),
        },
    },
    'boxing-930585': {
        'orozco-soto-gomez-rumble-in-the-den-stroudsburg': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Jaydlyn Oropeza Soto and Maya Gomez Get a Stroudsburg Slot',
            'summary': (
                'The Wolf’s Den Boxing card has a published pairing worth catching before the rest of the '
                'afternoon unfolds.'
            ),
            'body': (
                'Jaydlyn Oropeza Soto and Maya Gomez are paired on the nine-bout list for Rumble in the '
                'Den 6. It’s an amateur show on Feb. 13 at the Wolf’s Den Boxing address on Main Street '
                'in Stroudsburg, with bouts advertised to start at 2 p.m.\n\n'
                'Daniel Perez against David DiTota and Jeshoua Bell against Alex Velazquez are also on '
                'the bill. You can go for one boxer and leave knowing three or four more. For a Saturday '
                'afternoon club show, that’s a better reason to get to the gym early than waiting for '
                'whichever matchup ends up closing the program.'
            ),
        },
        'noah-mcqueen-ari-jackson-rumble-in-the-den-6': {
            'published_at': '2026-12-17T18:57:59+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Noah McQueen Has a Second Date on the Winter Boxing Calendar',
            'summary': (
                'McQueen is listed opposite Ari Jackson at Rumble in the Den 6 in Stroudsburg.'
            ),
            'body': (
                'Noah McQueen has a busy winter on paper. He’s listed against Isaac Sanchez in Belleville, '
                'New Jersey, in January. Four weeks later, he’s booked to face Ari Jackson at Rumble in the '
                'Den 6. Wolf’s Den Boxing is putting on the Feb. 13 amateur card at 564 Main Street in '
                'Stroudsburg, with the first bout advertised for 2 p.m.\n\n'
                'There are nine announced pairings, including Jaydlyn Oropeza Soto against Maya Gomez and '
                'Temirlan Kenzhebayev against Charles Ludwig. McQueen’s two dates give fans one boxer to '
                'follow across state lines. The Pennsylvania card gives him a second opponent four weeks '
                'after the Belleville date.'
            ),
        },
    },
    'mma-new-money-fight-club-9-mx55wiek': {
        'eddie-garcia-new-money-return-san-francisco': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Eddie Garcia Has Already Made His Mark at New Money',
            'summary': (
                'The Oakland welterweight has a previous knockout on a New Money card. Garrett Thompson '
                'is next.'
            ),
            'body': (
                'Eddie Garcia has already won by knockout under the New Money banner. Alexander Myers was '
                'on the other side of that result at the Continental Club in Oakland in November 2025. On '
                'Feb. 20, Garcia is booked against Garrett Thompson when New Money Fight Club goes across '
                'the bay to City Nights in San Francisco.\n\n'
                'Thompson has won four of his six amateur MMA bouts. Garcia has won three of five. '
                'They’re scheduled for three three-minute rounds at 170 pounds. The Myers fight gives you '
                'footage of Garcia bringing a night to an early end. Thompson has enough experience to '
                'make it interesting if those first few exchanges don’t go the same way.'
            ),
        },
        'garcia-thompson-welterweights-new-money-fight-club-9': {
            'published_at': '2026-12-17T18:57:59+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Three Welterweight Bouts Give New Money Fight Club 9 a Shape',
            'summary': (
                'Eddie Garcia and Garrett Thompson have more than ten amateur bouts between them. Four other '
                'welterweights are listed at 0–0.'
            ),
            'body': (
                'Eddie Garcia is 3–2. Garrett Thompson is 4–2. They meet at City Nights in San Francisco on '
                'Feb. 20, and their bout offers the most experience of the three welterweight pairings '
                'announced so far. It also has the longest rounds. Garcia and Thompson are booked for three '
                'three-minute rounds at New Money Fight Club 9.\n\n'
                'The other four welterweights on the board are listed at 0–0. Alexander Johnston meets Luis '
                'Ventura, and Jose Lopez faces Drew Harr. Both of those matchups are scheduled for '
                'two-minute rounds. You can watch the same weight class three times in one night and see '
                'what a first amateur outing looks like alongside two fighters with 11 bouts between them.'
            ),
        },
    },
    'mma-bakersfieldcombat-mwe3mgnz': {
        'parker-alvarez-anthony-leon-bakersfield-175': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Alvarez and Leon Have the 175-Pound Spot in Bakersfield',
            'summary': (
                'Their bout is the heaviest matchup on the portion of the Feb. 27 card released so far.'
            ),
            'body': (
                'Parker Alvarez and Anthony Leon are booked for 175 pounds at the Kern County Fairgrounds '
                'on Feb. 27. The other two published matchups are at 125, so theirs will bring a 50-pound '
                'swing from one part of the Bakersfield Combat card to another.\n\n'
                'Alvarez and Leon are scheduled for three two-minute rounds. The flyweight fight between '
                'Markus Thomas and Fernando Plascencia runs on a longer clock. That leaves the heavier '
                'pairing with less time to change a round once it starts getting away. If you’re going '
                'for the two flyweight fights, the 175-pound booking is a good reason to keep an eye on '
                'the rest of the order.'
            ),
        },
        'thomas-plascencia-flyweights-bakersfield-combat': {
            'published_at': '2026-12-17T18:57:59+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Two Flyweight Bouts, Two Clocks at Bakersfield Combat',
            'summary': (
                'Markus Thomas and Fernando Plascencia are booked for three-minute rounds on the Feb. 27 '
                'card.'
            ),
            'body': (
                'Two of the three announced fights for Bakersfield Combat are at 125 pounds. They’ll run on '
                'different clocks. Markus Thomas and Fernando Plascencia are booked for three three-minute '
                'rounds. Reymoore Santos and Adam Perez have three two-minute rounds. If both go the '
                'distance, Thomas and Plascencia will have fought three minutes longer.\n\n'
                'The other matchup on the board is Parker Alvarez against Anthony Leon at 175 pounds. The '
                'card is scheduled for Feb. 27 at the Kern County Fairgrounds. For now, the flyweight '
                'pairings are the reason to give the Bakersfield bill a closer look. A close fight can look '
                'very different when there’s another minute left in every round.'
            ),
        },
    },
    'fightertix-2785': {
        'dougherty-mitchell-lightweight-title-aries-knoxville': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Brandon Dougherty and Zach Mitchell Have a Belt Fight at Aries 37',
            'summary': (
                'The lightweight title bout joins Jankowski–Silvey on the March 5 Knoxville card.'
            ),
            'body': (
                'Jeff Jankowski and Adam Silvey are fighting for a middleweight belt at Aries 37. There’s '
                'a second title on the March 5 bill at Cotton Eyed Joe. Brandon Dougherty and Zach '
                'Mitchell are booked for the lightweight championship at 155.\n\n'
                'That makes Dougherty–Mitchell a fight to catch in its own right. The promotion has also '
                'booked Brody Ford against Thomas Greer at bantamweight and Christon Bush against Jadin '
                'Jones at flyweight, but the lightweight pairing brings another belt into the room. If '
                'you’re going to Knoxville for one title fight, make room in the night for the other.'
            ),
        },
        'jankowski-silvey-middleweight-title-aries-37': {
            'published_at': '2026-12-17T18:57:59+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Jeff Jankowski and Adam Silvey Have the Title Fight at Aries 37',
            'summary': (
                'Their 185-pound matchup is booked for March 5 at Cotton Eyed Joe in Knoxville.'
            ),
            'body': (
                'Knoxville’s Aries Fight Series card already has matchups at 125, 135, 155 and 185 pounds. '
                'The belt is at the heaviest of those weights. Jeff Jankowski and Adam Silvey are booked for '
                'the middleweight title on March 5 at Cotton Eyed Joe.\n\n'
                'The rest of the announced bill gives fans three more matchups to put next to that one. '
                'Brandon Dougherty meets Zach Mitchell at lightweight, Brody Ford faces Thomas Greer at '
                'bantamweight, and Christon Bush takes on Jadin Jones at flyweight. There’s a 60-pound '
                'spread between Bush and Jones and the title pairing. One trip to Cotton Eyed Joe gets you a '
                'look at four very different divisions.'
            ),
        },
    },
    'mma-zhong-luo-cage-fight-series-l1933': {
        'castro-hayward-first-amateur-booking-kezar': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Pablo Castro Gets His First Listed MMA Fight at Kezar',
            'summary': (
                'The Hayward bantamweight is booked against Jason Xiong at the Zhong Luo Cage Fight '
                'Series.'
            ),
            'body': (
                'Pablo Castro’s first listed amateur MMA opponent already knows what it’s like to win in '
                'the same building. Castro is booked against Jason Xiong on March 20 at Kezar Pavilion. '
                'Xiong won by third-round stoppage there in November, while Castro is listed at 0–0.\n\n'
                'Castro comes from Hayward and Xiong from Rohnert Park. The fight gives the two Bay Area '
                'amateurs a small amount of time to find their feet: three two-minute rounds at 135 '
                'pounds. Xiong’s first outing in this room went into the third. Castro’s first trip into '
                'an amateur cage is the other side of that matchup, and it’s the part no existing fight '
                'footage can answer.'
            ),
        },
        'jason-xiong-pablo-castro-kezar-bantamweight': {
            'published_at': '2026-12-17T18:57:59+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Jason Xiong Goes Back to Kezar at a Lighter Weight',
            'summary': (
                'The Rohnert Park amateur won there at 145 pounds. He’s booked at 135 against Pablo Castro.'
            ),
            'body': (
                'Jason Xiong’s first amateur MMA win came at Kezar Pavilion in November. He stopped Subeedei '
                'Ulziibulag 44 seconds into the third round at 145 pounds. When Xiong goes back to the same '
                'building March 20, he’ll be booked 10 pounds lighter.\n\n'
                'The Rohnert Park fighter meets Hayward’s Pablo Castro at bantamweight on the Zhong Luo Cage '
                'Fight Series card. Castro is listed at 0–0. The fight is scheduled for three two-minute '
                'rounds, the same format Xiong fought under in November. The venue and the clock are '
                'familiar. The weight and the man across from him are different.'
            ),
        },
    },
    'ca-fight-club-oc-2027-02-11': {
        'fight-club-oc-from-the-ballroom-to-the-hangar': {
            'title': 'How Fight Club OC Took Thursday Fight Night From the Ballroom to The Hangar',
            'type': 'Event guide',
            'published_on': '2026-12-14',
            'summary': 'The Feb. 11 show in Costa Mesa carries on a club-fight tradition Roy Englebrecht built at the Irvine Marriott.',
            'body': (
                'Before Fight Club OC took over Thursday nights at The Hangar in Costa Mesa, Roy '
                'Englebrecht was putting on boxing shows in an Irvine hotel ballroom. SOCA Fights '
                'traces the current series to Battle in the Ballroom, a 25-year run at the Irvine '
                'Marriott. Shane Mosley and Johnny Tapia both fought there, according to the '
                'promoter. The ballroom was one of those rooms where an Orange County crowd could see '
                'a fighter up close long before the name meant much on a marquee.'
                '\n\n'
                'Englebrecht started putting MMA on the ballroom shows in 2007. Fight Club OC '
                'followed in 2011 and kept both sports on the same bill. The December 2026 program '
                'gives a sense of how that works in practice. Between six-round boxing bouts, '
                'including one featuring Santa Ana junior welterweight Johnny Canas, the promoter '
                'listed a three-round MMA fight. Someone who comes for the boxing can get a look at '
                'the local MMA scene on the same ticket.'
                '\n\n'
                'The series returns to The Hangar at the OC Fair & Event Center on Thursday, Feb. 11. '
                'SOCA lists doors at 6 p.m. and the first bout at 7 p.m. Public parking is through '
                'Gate 1. It’s the first of several Costa Mesa dates the promoter has posted for 2027, '
                'with April 8, June 10 and August 26 also on the calendar.'
            ),
            'sources': [
                ['SOCA Fights promotion history',
                 'https://socafights.com/about/'],
                ['December 2026 Fight Club OC program',
                 'https://socafights.com/events/fight-club-oc-december-10-2026/'],
                ['February 11 event, parking and schedule',
                 'https://socafights.com/events/fight-club-oc-february-11-2027/'],
            ],
        },
    },
    'mma-a1-combat-prospect-series-4-mxfb31kn': {
        'a1-combat-prospect-series-sacramento-guide': {
            'title': 'What Urijah Faber’s Prospect Series Brings to Sacramento MMA',
            'type': 'Event guide',
            'published_on': '2026-12-14',
            'summary': 'A1 Combat’s Jan. 24 show at the DoubleTree puts amateur fighters on a card of their own.',
            'body': (
                'Sacramento crowds know Urijah Faber as the California Kid. At the DoubleTree on Jan. '
                '24, his name is on the paperwork as the promoter. The California Amateur Mixed '
                'Martial Arts Organization lists A1 Combat Prospect Series 4 as an amateur show. That '
                'makes it a different kind of ticket from the A1 card that brought both pros and '
                'amateurs to Cal Expo in October.'
                '\n\n'
                'The DoubleTree is familiar ground for the promotion. CAMO’s records show an amateur '
                'A1 event there in August 2026, followed that fall by A1 Combat 37 at Cal Expo. Those '
                'two dates tell you more about A1’s place in the city than Faber’s name alone. The '
                'promotion can put on a mixed pro-am show across town and still come back to the '
                'hotel for a night devoted to amateurs.'
                '\n\n'
                'For regulars who follow fighters from gym to gym, that’s a reason to pay attention '
                'early. A name on an amateur program can become a familiar one over several local '
                'shows. You get to follow the work between appearances, the changes in weight or '
                'style and the way a fighter settles into a crowd.'
                '\n\n'
                'CAMO lists a 5 p.m. start on Sunday, Jan. 24, at the DoubleTree Sacramento, 2001 '
                'Point West Way. The regulator’s event listing is the place to check for card '
                'updates.'
            ),
            'sources': [
                ['CAMO event listing',
                 'https://camomma.org/events/a1-combat-prospect-series-4-mxfb31kn'],
                ['CAMO promoter and event history',
                 'https://camomma.org/promoters/42b77f5d-af0c-4b49-81b4-7196a9946460'],
                ['UFC career profile',
                 'https://www.ufc.com/athlete/urijah-faber'],
            ],
        },
    },
    'mma-hendo-s-fight-night-27-mw2m20qv': {
        'hendos-fight-night-temecula-guide': {
            'title': 'Why Hendo’s Fight Night Keeps Coming Back to the Same Temecula Gym',
            'type': 'Event guide',
            'published_on': '2026-12-14',
            'summary': 'Dan Henderson’s Feb. 6 show pairs a youth session with an adult amateur card at the gym that has hosted the series for years.',
            'body': (
                'Dan Henderson took fights in the UFC and PRIDE. In Temecula, the show that bears his '
                'nickname keeps coming back to his own gym. The California Amateur Mixed Martial Arts '
                'Organization has Hendo’s Fight Night listings at Dan Henderson’s Athletic Fitness '
                'Center going back at least to 2023. Its records show five dates there in 2026, from '
                'January through November.'
                '\n\n'
                'That repetition is part of the show’s standing in town. A fighter’s coaches and '
                'family know where to go. Fans who want to follow the local amateurs can return to '
                'the same room a few months later. Henderson’s name may get a first-time spectator '
                'through the door. The steady run of cards is what gives that spectator a reason to '
                'come back.'
                '\n\n'
                'The Feb. 6 ticket page makes the local emphasis especially clear. The organizer has '
                'Hendo’s Future Champions, its youth session, on the afternoon schedule before the '
                'adult amateur card. Henderson is listed as the host.'
                '\n\n'
                'Both sessions are at the Athletic Fitness Center, 27901 Jefferson Avenue in '
                'Temecula. The organizer lists doors at 11 a.m. and the youth session at 1 p.m. CAMO '
                'and the ticket page show different start times for the adult event. Check the '
                'organizer’s latest ticket details before heading over for the evening card.'
            ),
            'sources': [
                ['CAMO event listing',
                 'https://camomma.org/events/hendo-s-fight-night-27-mw2m20qv'],
                ['CAMO promoter and event history',
                 'https://camomma.org/promoters/36251acb-8dd3-4d95-9be0-a263e8b315ca'],
                ['Organizer ticket schedule',
                 'https://hendossportsmanagement.ticketspice.com/hendos-fight-night-27'],
                ['UFC career profile',
                 'https://www.ufc.com/athlete/dan-henderson'],
            ],
        },
    },
    'registry-9ae74604-427b-4ec4-a7cc-64ef735b5977': {
        'drew-gigax-first-round-tko-warriors-series-4': {
            'published_at': '2026-12-13T21:52:22+00:00',
            'published_on': '2026-12-13',
            'type': 'Results',
            'title': 'Drew Gigax Stops Pawel Zawistowski in One Round to Win Inaugural WBC Kickboxing Title',
            'summary': 'Warriors Cup confirmed a first-round TKO for Gigax in the Warriors Series IV main event at Madison Square Garden.',
            'body': (
                'Drew Gigax needed one round to settle his rematch with Pawel Zawistowski. Warriors Cup'
                ' confirmed to Hotdog Fighting that Gigax won by first-round TKO on Saturday, Dec. 12, in'
                ' the Warriors Series IV main event at the Infosys Theater at Madison Square Garden. The win'
                ' made him the first WBC Kickboxing super middleweight national champion.'
                '\n\nGigax and Zawistowski first met in 2025 for a WBC Muay Thai national title. Gigax won that'
                " meeting by unanimous decision. Saturday's rematch put a new belt on the line under"
                ' kickboxing rules. This time, the judges had no decision to make.'
            ),
        },
    },
    'ak-event-7c62199c99a3c0811c': {
        'afc-180-military-appreciation-night-guide': {
            'published_at': '2026-12-11T03:42:08+00:00',
            'published_on': '2026-12-10',
            'type': 'Card preview',
            'title': 'AFC 180 Brings Military Appreciation Night to Anchorage',
            'summary': (
                'Alaska Fighting Championship returns to Sullivan Arena on Jan. 23 with an all-ages '
                'card featuring pro and amateur MMA.'
            ),
            'body': (
                'Alaska Fighting Championship returns to Sullivan Arena on Saturday, Jan. 23, for '
                'AFC 180. The Anchorage event is billed as Military Appreciation Night and is open '
                'to all ages. The promoter lists a 7:30 p.m. Alaska time start, and the event '
                'listing gives a 6:30 p.m. door time.\n\n'
                'The advertised program includes professional and amateur MMA, along with Muay Thai '
                'and bare-knuckle bouts. Fans who come primarily for MMA can use the final bout '
                'order to see where the MMA matches fall. The promoter has announced the date and '
                'format, with individual pairings still to come.\n\n'
                'Sullivan Arena is at 1600 Gambell Street in Anchorage. The promotion links to '
                'Afton Tickets for admission and lists Zone Sports as its streaming partner.'
            ),
            'sources': [
                ['Alaska Fighting Championship announcement',
                 'https://alaskafighting.com/'],
                ['AFC 180 tickets',
                 'https://aftontickets.com/afc180'],
                ['Military Appreciation Night listing and door time',
                 'https://tkotix.com/mma/'],
            ],
        },
        'afc-180-sullivan-arena-mma-history': {
            'published_at': '2026-12-11T03:42:08+00:00',
            'published_on': '2026-12-10',
            'type': 'Feature',
            'title': 'Before the UFC, Lauren Murphy and Jared Cannonier Fought at Sullivan Arena',
            'summary': (
                'AFC 180 returns to the Anchorage arena where two future UFC title challengers '
                'built their records.'
            ),
            'body': (
                'Before Lauren Murphy and Jared Cannonier challenged for UFC titles, both won '
                'Alaska Fighting Championship bouts at Sullivan Arena. AFC returns to that same '
                'Anchorage venue on Jan. 23 for AFC 180, its Military Appreciation Night.\n\n'
                'Murphy, who grew up in Eagle River, beat Willow Bailey at AFC 79 in January 2011. '
                'She went on to win Invicta FC’s bantamweight championship and challenged Valentina '
                'Shevchenko for the UFC flyweight title in 2021. Her career took her through '
                'several promotions, with some of her earliest professional bouts staged in Alaska.\n\n'
                'Cannonier reached the UFC by a different route. At AFC 104 in January 2014, he '
                'went five rounds with Tony Lopez at Sullivan Arena and won a split decision. He '
                'debuted in the UFC at heavyweight the following January and eventually challenged '
                'Israel Adesanya for the middleweight title in 2022.\n\n'
                'AFC 179 also took place at Sullivan Arena in November. The January show brings '
                'professional and amateur MMA back to the building. Murphy and Cannonier’s records '
                'show what a fight in that room can turn out to mean years later.'
            ),
            'sources': [
                ['Murphy’s AFC 79 result',
                 'https://www.sherdog.com/events/Alaska-Fighting-Championship-79-Champions-15837'],
                ['Murphy’s career in Alaska and the UFC',
                 'https://alaskasportsreport.com/2025/07/ufc-fighter-lauren-murphy-named-alaska-athlete-of-the-week-after-final-bout-of-remarkable-career/'],
                ['Cannonier’s AFC 104 result and venue',
                 'https://rcmma.com/jared-cannonier/'],
                ['Cannonier’s UFC record',
                 'https://www.ufc.com/athlete/jared-cannonier'],
                ['AFC 179 event archive',
                 'https://akconcerts.com/events/alaska-fighting-championship-179-sullivan-arena-2026-11-28/'],
                ['AFC 180 announcement',
                 'https://alaskafighting.com/'],
            ],
        },
    },
    'boxing-930708': {
        'victorville-annual-boxing-show-guide': {
            'published_at': '2026-12-10T22:50:32+00:00',
            'published_on': '2026-12-10',
            'type': 'Card preview',
            'title': 'Victorville Gets a Sunday Afternoon Amateur Boxing Card',
            'summary': (
                'High Desert Boxing Club brings a Sunday amateur card to 15411 Village Drive on '
                'Dec. 13.'
            ),
            'body': (
                'High Desert Boxing Club is opening its Village Drive gym for a sanctioned amateur '
                'show on Sunday, Dec. 13. USA Boxing lists the annual show from 1 to 5 p.m. at '
                '15411 Village Drive in Victorville, leaving enough room on the calendar to catch '
                'local boxing and still have the evening free.\n\n'
                'The published event notice gives the window for the show and lists Francisco '
                'Castro as the contact. It names Geron Sheppard as the ringside physician. '
                'Individual opponents and walkout times haven’t been published on that notice, so '
                'anyone coming for a particular boxer should confirm the schedule with the club.\n\n'
                'The boxing gym’s training schedule usually runs Monday through Thursday. On '
                'Sunday, the same room will have a ringside physician and an afternoon set aside '
                'for competition. It’s the only Sunday California boxing show on the statewide USA '
                'Boxing calendar this weekend.'
            ),
            'sources': [
                ['USA Boxing date, venue and event contact',
                 'https://usaboxing.webpoint.us/wp15/Events2/ViewEvt-wp.php?EventID=930708'],
                ['High Desert Boxing Club',
                 'https://www.highdesertboxing.com/'],
                ['USA Boxing California calendar',
                 'https://usaboxing.webpoint.us/wp15/Events2/Events-wp.php?evtc_CategoryGroup=Sanctioned+Event&evt_State=CA&FRM=Y&RF=ST'],
            ],
        },
        'high-desert-boxing-club-victorville-home-shows': {
            'published_at': '2026-12-10T22:50:32+00:00',
            'published_on': '2026-12-10',
            'type': 'Feature',
            'title': 'High Desert Boxing Club Builds on a Run of Home Shows in Victorville',
            'summary': (
                'The Village Drive gym adds another sanctioned home show to a calendar that '
                'stretches back to 2024 and beyond.'
            ),
            'body': (
                'High Desert Boxing Club put a show called Return of the Champs on the USA Boxing '
                'calendar in December 2024. A Sunday show at the same gym followed on the August '
                '2025 calendar. The annual show on Dec. 13 adds another date at the Village Drive '
                'gym.\n\n'
                'Francisco Castro is the link between the three listings. USA Boxing names him as '
                'the sanction holder for the earlier cards and the event contact for Sunday. The '
                'club is keeping the same afternoon window it listed for the 2024 and 2025 shows.\n\n'
                'During the week, the club advertises classes for people eight and older, followed '
                'by open gym time. The annual show gives local spectators a different way to get to '
                'know the club. It also gives the High Desert a home date on a weekend when other '
                'sanctioned cards are taking place in Cudahy and San Jose.'
            ),
            'sources': [
                ['Return of the Champs in 2024',
                 'https://usaboxing.webpoint.us/wp15/Events2/ViewEvt-wp.php?EventID=272559'],
                ['August 2025 Victorville show',
                 'https://usaboxing.webpoint.us/wp15/Events2/ViewEvt-wp.php?EventID=548207'],
                ['Annual show sanction listing',
                 'https://usaboxing.webpoint.us/wp15/Events2/ViewEvt-wp.php?EventID=930708'],
                ['Gym classes',
                 'https://www.highdesertboxing.com/'],
                ['California Regional calendar',
                 'https://hotdogfighting.com/regional/boxing?state=ca'],
            ],
        },
    },
    'boxing-930577': {
        'cudahy-december-boxing-event-guide': {
            'published_at': '2026-12-10T22:50:32+00:00',
            'published_on': '2026-12-10',
            'type': 'Card preview',
            'title': 'Nineteen Prematched Bouts Listed for Cudahy’s December Boxing Show',
            'summary': (
                'Cudahy Boxing Club’s Dec. 12 afternoon show is scheduled for the Bill Greene '
                'Sports Complex.'
            ),
            'body': (
                'Cudahy Boxing Club brings a Saturday afternoon amateur show to the Bill Greene '
                'Sports Complex on Dec. 12. USA Boxing’s event posting describes 19 prematched '
                'bouts and gives a window from just after 1 p.m. to 4 p.m. The show is at 4835 '
                'Clara Street in Cudahy.\n\n'
                'The listing directs participants to Konquer and says USA Boxing registration will '
                'be unavailable at the show. For spectators, the three-hour window makes this a '
                'daytime card. The sanction listing gives the planned count without naming the '
                'boxers or assigning a running order.\n\n'
                'If you’re coming to see a particular boxer, confirm the expected bout time with '
                'the host before heading over. USA Boxing lists Hilario Felix as the event contact. '
                'The scheduled count describes the plan for Saturday, and the final number of bouts '
                'can change.'
            ),
            'sources': [
                ['USA Boxing event listing and host contact',
                 'https://usaboxing.webpoint.us/wp15/Events2/ViewEvt-wp.php?EventID=930577'],
            ],
        },
        'cudahy-boxing-program-and-home-show': {
            'published_at': '2026-12-10T22:50:32+00:00',
            'published_on': '2026-12-10',
            'type': 'Feature',
            'title': 'Cudahy’s Park Boxing Program Has a Home Show on Clara Street',
            'summary': (
                'The Clara Street show puts the city’s year-round boxing program and its previous '
                'sanctioned cards in focus.'
            ),
            'body': (
                'On a normal week, Cudahy’s city boxing program runs at the fitness center in Lugo '
                'Park. On Saturday, Dec. 12, Cudahy Boxing Club will stage its December amateur '
                'show at the Bill Greene Sports Complex on Clara Street. Both addresses are useful '
                'for a family exploring local boxing. Lugo Park is where the city lists its '
                'classes, and Clara Street is where USA Boxing lists Saturday’s bouts.\n\n'
                'Cudahy has hosted sanctioned boxing at the Clara Street site before. The city’s '
                'June 2024 report says its second annual boxing tournament drew 14 USA '
                'Boxing-sanctioned bouts to the Clara Park Sports Complex that May. The date on '
                'Saturday’s listing puts another club show in a city with a year-round place for '
                'people to train.\n\n'
                'For families who catch the show and want to know how to get into the sport '
                'locally, the city keeps boxing registration open year-round and posts the Lugo '
                'Park fitness center hours on its recreation page.'
            ),
            'sources': [
                ['Cudahy’s boxing program',
                 'https://www.cityofcudahyca.gov/272/Youth-Sports'],
                ['City report on the 2024 tournament',
                 'https://www.cityofcudahyca.gov/DocumentCenter/View/1977/Bi-Monthly-CM-Report--June-1-2024?bidId=#page=3'],
                ['Dec. 12 sanction listing',
                 'https://usaboxing.webpoint.us/wp15/Events2/ViewEvt-wp.php?EventID=930577'],
            ],
        },
    },
    'tx-lone-star-fight-league-7': {
        'hills-adkins-first-womens-title': {
            'published_at': '2026-12-10T22:25:45+00:00',
            'published_on': '2026-12-10',
            'type': 'Card preview',
            'title': 'Lexi Hills and Maci Adkins Fight for Lone Star’s First Women’s MMA Title',
            'summary': (
                'Grand Prairie gets an inaugural strawweight champion on a card with four amateur '
                'MMA belts at stake.'
            ),
            'body': (
                'Lone Star Fight League will crown its first women’s MMA champion Saturday, Dec. '
                '12. Lexi Hills and Maci Adkins are booked for the amateur strawweight belt at the '
                'Pagoda Event Center in Grand Prairie. The promotion announced the milestone on its '
                'event page, and the Texas bout registry lists the pairing.\n\n'
                'The new belt gives a 115-pound matchup a place alongside the men’s middleweight, '
                'light heavyweight and heavyweight title fights on the same card. The immediate '
                'result is a champion. The longer story is whether Lone Star keeps booking the '
                'division often enough to build a group of challengers around her.\n\n'
                'LSFL 7 also includes K-1 kickboxing. The promoter lists doors at 6 p.m. Central '
                'and the first fight at approximately 7 p.m. Hills and Adkins are the matchup to '
                'circle if you want to see where the promotion’s women’s MMA division begins.'
            ),
            'sources': [
                ['Promoter’s championship announcement',
                 'https://www.lonestarfightleague.com/events'],
                ['Combat Registry bout list',
                 'https://www.combatreg.com/events/Lone-Star-Fight-League-7%3A6d306f13-8edb-4523-9e03-6be30e0d1eb0'],
                ['Venue, tickets and schedule',
                 'https://lonestarfightleague.ticketsauce.com/e/lone-star-fight-league-series-7/tickets'],
            ],
        },
    },
    'tx-elevate-fight-night-23': {
        'houston-elevate-23-five-rounds': {
            'published_at': '2026-12-10T22:25:45+00:00',
            'published_on': '2026-12-10',
            'type': 'Card preview',
            'title': 'Two Five-Round Muay Thai Bouts Cap Houston’s Elevate 23 Lineup',
            'summary': (
                'Alyssa Clark faces Melannie Villalon and Baldomero Zamora meets D’Andre Glasper on '
                'a Friday card that also features amateur MMA.'
            ),
            'body': (
                'Elevate Fight Night 23 keeps changing rule sets on Friday, Dec. 11, at Houston’s '
                'ULH Event Center. The published lineup mixes amateur MMA and Muay Thai, and the '
                'two bouts listed for five rounds are both Muay Thai. Alyssa Clark faces Melannie '
                'Villalon, and Baldomero Zamora meets D’Andre Glasper.\n\n'
                'Those extra rounds give the two pairings a different rhythm from the three-round '
                'bouts elsewhere on the card. Fans can see how each matchup changes once the '
                'fighters have spent several rounds reading each other. The listing gives both '
                'pairings a catchweight designation.\n\n'
                'For MMA fans, there’s a three-round flyweight bout between Ezequiel Lara and Alex '
                'Savva, plus a bantamweight matchup between Jordan Hattarr and Adel Martinez. Lara '
                'and Savva give the card a 125-pound MMA bout to follow before the longest Muay '
                'Thai matchups on the published running order.'
            ),
            'sources': [
                ['Combat Registry bout list',
                 'https://www.combatreg.com/events/Elevate-Fighting-Championship-Amateur-Series-23%3A2cd53a05-faf1-46d9-914d-2ecad565cc2e'],
                ['Promoter’s event page',
                 'https://elevate-fc.tv/registration-december-11th-2026/'],
            ],
        },
    },
    'fl-gamebred-13-miami-mayhem': {
        'holobaugh-quinones-advance-gamebred-miami-mayhem': {
            'published_at': '2026-12-12T19:21:50+00:00',
            'published_on': '2026-12-12',
            'type': 'Event recap',
            'title': 'Holobaugh Beats Peña, Draws Quiñones in Gamebred’s Lightweight Final',
            'summary': (
                'Kurt Holobaugh and Landon Quiñones both took unanimous decisions in Miami. Said Sowma'
                ' and Tafon Nchukwi advanced on the heavyweight side.'
            ),
            'body': (
                'Landon Quiñones had already booked his place in the lightweight final when Kurt '
                'Holobaugh and Luis Peña came out for the main event Friday at Unlocked Wynwood. '
                'Quiñones had beaten Brandon Girtz by unanimous decision. Three rounds later, '
                'Holobaugh took the same verdict against Peña in a matchup of former UFC fighters.'
                '\n\nThe heavyweight finalists earned their places in different ways. Said Sowma stopped'
                ' Jordan Heiderman at 2:23 of the first round. Tafon Nchukwi went all three rounds with'
                ' Daniel James and won a split decision.'
                '\n\nAlex Caceres won a unanimous decision over Joshua Weems, and Sabah Homasi '
                'submitted Mike Jones in the first round. Renan Ferreira needed just 66 seconds '
                'to submit Edison Lopes in a separate heavyweight bout.'
            ),
            'reader_links': [
                ['Gamebred 13 bout results',
                 'https://www.sherdog.com/events/GFC-13-Gamebred-BareKnuckle-MMA-13-115299'],
                ['Miami Mayhem event details',
                 'https://www.gamebredfc.com/events/miami-mayhem/'],
            ],
        },
        'gamebred-grappling-opinion-miami-mayhem': {
            'published_at': '2026-12-11T03:55:55+00:00',
            'published_on': '2026-12-10',
            'type': 'Opinion',
            'title': 'The Grappling Is What Makes Gamebred’s Miami Card Worth Watching',
            'summary': (
                'The Dec. 11 lightweight semifinals are a reminder that submissions still shape '
                'bare-knuckle MMA.'
            ),
            'body': (
                'The most interesting part of Gamebred Miami Mayhem is what happens after a fight '
                'leaves standing range. The promotion’s rules allow wrestling and submissions. The '
                'lightweight tournament has already produced results that make those parts of the '
                'sport worth watching.\n\n'
                'Kurt Holobaugh won his October quarterfinal by armbar. Luis Peña won an earlier '
                'tournament bout by submission and then put away Rafael Alves with strikes. Those '
                'outcomes make the main event more than a contest between two former UFC '
                'lightweights trading the same kinds of exchanges.\n\n'
                'I’ll be watching how long each man can keep a fight in the phase that suits him. '
                'The other side of the bracket also offers a useful comparison. Brandon Girtz went '
                'to a decision in his quarterfinal, and Landon Quiñones found a finish in the '
                'third. Friday’s lightweight pairings have already shown several ways a Gamebred '
                'fight can unfold.'
            ),
            'sources': [
                ['Gamebred’s Miami Mayhem announcement',
                 'https://www.gamebredfc.com/events/miami-mayhem/'],
                ['Gamebred’s professional rules',
                 'https://www.gamebredfc.com/professional-rules/'],
                ['Miami Mayhem fight and quarterfinal notes',
                 'https://www.bthmedia.co.uk/post/gamebred-bareknuckle-mma-13'],
                ['Peña’s tournament run',
                 'https://bareknuckletonight.com/events/fight-cards/gamebred-fc-miami-mayhem'],
            ],
        },
        'pena-holobaugh-gamebred-semifinals': {
            'published_at': '2026-12-10T22:25:45+00:00',
            'published_on': '2026-12-10',
            'type': 'Card preview',
            'title': 'Peña and Holobaugh Fight for a Place in Gamebred’s Lightweight Final',
            'summary': (
                'Two former UFC lightweights headline Friday in Miami, with Brandon Girtz and '
                'Landon Quiñones on the other side of the bracket.'
            ),
            'body': (
                'Luis Peña and Kurt Holobaugh meet Friday, Dec. 11, at Unlocked Wynwood in Miami '
                'with a place in Gamebred’s bare-knuckle MMA lightweight final at stake. The winner '
                'will come out of a field that also includes Brandon Girtz and Landon Quiñones, who '
                'fight in the other semifinal on the same card.\n\n'
                'Holobaugh enters after a second-round submission of Jhonasky Sojo in the '
                'quarterfinal. He won the lightweight season of The Ultimate Fighter in 2023 by '
                'submitting Austin Hubbard. Peña had his own early submission in this tournament, '
                'beating Carlos Alexandre in the opening round of the bracket. The two have brought '
                'their grappling success into a format often billed around its stand-up exchanges.\n\n'
                'Miami also hosts the heavyweight semifinals. The tournament gives Friday an '
                'immediate payoff beyond the main event result. By the end of the card, fans should '
                'know both finalists in each division.'
            ),
            'sources': [
                ['Gamebred’s official Miami Mayhem card',
                 'https://www.gamebredfc.com/events/miami-mayhem/'],
                ['Semifinals and previous Gamebred bouts',
                 'https://bareknuckletonight.com/events/fight-cards/gamebred-fc-miami-mayhem/'],
                ['Fight-week card coverage',
                 'https://www.mmamania.com/bare-knuckle-boxing-results-rules-ppv/490949/gamebred-bareknuckle-mma-fight-card-start-time-date-and-location-pena-vs-holobaugh'],
            ],
        },
        'alex-caceres-joshua-weems-fight-to-catch': {
            'published_at': '2026-12-10T03:55:55+00:00',
            'published_on': '2026-12-09',
            'type': 'Opinion',
            'title': 'Alex Caceres vs. Joshua Weems Is the Prelim Worth Getting There Early For',
            'summary': (
                'Caceres brings a long UFC résumé to a featherweight matchup with Weems on the Dec. '
                '11 undercard.'
            ),
            'body': (
                'If I could watch only one matchup outside the Gamebred semifinals, I’d start with '
                'Alex Caceres against Joshua Weems. The featherweights are listed on the Dec. 11 '
                'Miami Mayhem prelims. Caceres spent years in the UFC, while Weems made his Octagon '
                'debut against Christian Rodriguez in 2022.\n\n'
                'Caceres has won UFC fights by decision, knockout and submission. One of his '
                'best-known finishes came in December 2022, when he stopped Julian Erosa in the '
                'first round. That range of results makes him a more interesting undercard name '
                'than a familiar face alone would suggest.\n\n'
                'Friday gives viewers a chance to see which parts of that game show up in '
                'Gamebred’s format. Weems gets an established name across from him, and the '
                'audience gets a featherweight fight before the evening turns to the heavier '
                'tournament stakes.'
            ),
            'sources': [
                ['Dec. 11 fight-week lineup',
                 'https://www.mmamania.com/bare-knuckle-boxing-results-rules-ppv/490949/gamebred-bareknuckle-mma-fight-card-start-time-date-and-location-pena-vs-holobaugh'],
                ['Caceres’s UFC history',
                 'https://www.ufc.com/athlete/alex-caceres'],
                ['Caceres–Erosa event results',
                 'https://www.ufc.com/event/ufc-fight-night-december-17-2022?language_content_entity=ru&page=1'],
                ['Weems’s UFC appearance',
                 'https://www.ufc.com/athlete/josh-weems'],
            ],
        },
        'ronson-araujo-gamebred-cross-rules-prelim': {
            'published_at': '2026-12-09T03:55:55+00:00',
            'published_on': '2026-12-08',
            'type': 'Card preview',
            'title': 'Jesse Ronson and Valdir Araujo Bring Different Fight Histories to Wynwood',
            'summary': (
                'The listed middleweight prelim matches a BKB competitor with an Ultimate Fighter '
                'veteran.'
            ),
            'body': (
                'Jesse Ronson and Valdir Araujo are listed for a middleweight bout on the Gamebred '
                'Miami Mayhem prelims. The Dec. 11 pairing brings together two fighters who have '
                'followed different routes through combat sports.\n\n'
                'Ronson has fought in gloved MMA and has experience in bare-knuckle boxing through '
                'BKB. Araujo fought on the American Top Team side of The Ultimate Fighter 21, the '
                'season built around a rivalry with the Blackzilians. Friday brings both veterans '
                'into a format that permits strikes and grappling.\n\n'
                'The matchup is one of two advertised middleweight bouts on a card whose tournament '
                'action is at lightweight and heavyweight. It gives fans following the 185-pound '
                'division a reason to tune in before the semifinals.'
            ),
            'sources': [
                ['Dec. 11 fight-week lineup',
                 'https://www.mmamania.com/bare-knuckle-boxing-results-rules-ppv/490949/gamebred-bareknuckle-mma-fight-card-start-time-date-and-location-pena-vs-holobaugh'],
                ['Ronson’s BKB profile',
                 'https://bkbbareknuckle.com/brawler/jesse-ronson/'],
                ['Araujo’s Ultimate Fighter profile',
                 'https://www.ufc.com/athlete/valdir-araujo'],
                ['Gamebred’s professional rules',
                 'https://www.gamebredfc.com/professional-rules/'],
            ],
        },
        'renan-ferreira-guto-inocente-heavyweight-showcase': {
            'published_at': '2026-12-08T03:55:55+00:00',
            'published_on': '2026-12-07',
            'type': 'Card preview',
            'title': 'A PFL Champion Meets a GLORY Veteran in Miami',
            'summary': (
                'Renan Ferreira and Guto Inocente bring different heavyweight résumés to a Dec. 11 '
                'showcase.'
            ),
            'body': (
                'The two heavyweight semifinals aren’t the only big fights at Gamebred Miami '
                'Mayhem. Renan Ferreira is also listed against fellow Brazilian Guto Inocente in a '
                'separate heavyweight showcase on Dec. 11.\n\n'
                'Ferreira won the 2023 PFL heavyweight championship by stopping Denis Goltsov in '
                'the second round. He had to get through a difficult first round before he turned '
                'that fight around. Inocente brings experience in both MMA and kickboxing. GLORY '
                'credits him with seven wins in the promotion, and his MMA record includes '
                'appearances in the UFC and Strikeforce.\n\n'
                'Ferreira and Inocente have made their names in different corners of the '
                'heavyweight scene. Their fight gives the Miami card another way to look at the '
                'division while the four semifinalists settle who advances.'
            ),
            'sources': [
                ['Dec. 11 fight-week lineup',
                 'https://www.mmamania.com/bare-knuckle-boxing-results-rules-ppv/490949/gamebred-bareknuckle-mma-fight-card-start-time-date-and-location-pena-vs-holobaugh'],
                ['Miami Mayhem fight and quarterfinal notes',
                 'https://www.bthmedia.co.uk/post/gamebred-bareknuckle-mma-13'],
                ['Ferreira’s championship win',
                 'https://pflmma.com/index.php/news/renan-ferreira-secures-heavyweight-world-championship-potential-fights-with-ryan-bader-and-francis-ngannou-with-ko-victory'],
                ['Inocente’s GLORY profile',
                 'https://glorykickboxing.com/fighters/guto-inocente'],
            ],
        },
        'daniel-james-tafon-nchukwi-gamebred-heavyweight': {
            'published_at': '2026-12-07T03:55:55+00:00',
            'published_on': '2026-12-06',
            'type': 'Card preview',
            'title': 'Daniel James and Tafon Nchukwi Meet With a Heavyweight Final at Stake',
            'summary': (
                'A former Bellator headliner meets a Contender Series graduate in the Dec. 11 '
                'heavyweight semifinals.'
            ),
            'body': (
                'Daniel James and Tafon Nchukwi have both delivered stoppages on a big stage. On '
                'Dec. 11, they meet in a Gamebred heavyweight semifinal in Miami. The winner gets '
                'Jordan Heiderman or Said Sowma in the final.\n\n'
                'James headlined Bellator 293 in 2023 against Marcelo Golm. He stopped Golm 26 '
                'seconds into the third round. Nchukwi earned his UFC opportunity through Dana '
                'White’s Contender Series in 2020, stopping Al Matavao in the second round of a '
                'light heavyweight bout.\n\n'
                'Those results came at different stages of their careers and in different weight '
                'classes. Miami puts both men in the same heavyweight bracket, with a final on the '
                'line and another semifinal on the same card to determine the eventual opponent.'
            ),
            'sources': [
                ['Gamebred’s Miami Mayhem announcement',
                 'https://www.gamebredfc.com/events/miami-mayhem/'],
                ['Bellator 293 main event result',
                 'https://www.sherdog.com/events/Bellator-293-Golm-vs-James-96285'],
                ['Nchukwi’s Contender Series result',
                 'https://www.ufc.com/news/dana-whites-contender-series-results-week-6'],
            ],
        },
        'heiderman-sowma-gamebred-heavyweight-semifinal': {
            'published_at': '2026-12-06T03:55:55+00:00',
            'published_on': '2026-12-05',
            'type': 'Card preview',
            'title': 'Jordan Heiderman’s Next Test Is Said Sowma',
            'summary': (
                'Heiderman stopped Anthony Smith en route to a Gamebred heavyweight semifinal '
                'against a Bellator veteran.'
            ),
            'body': (
                'Jordan Heiderman’s win over Anthony Smith put a familiar name on his résumé. His '
                'next assignment is Said Sowma, who meets him in a heavyweight World Grand Prix '
                'semifinal at Gamebred Miami Mayhem on Dec. 11.\n\n'
                'Heiderman stopped Smith in the second round during Gamebred’s fall tournament run. '
                'Sowma has a noteworthy result of his own from his Bellator days. He upset former '
                'heavyweight champion Vitaly Minakov in 2021 after a finger injury forced a '
                'stoppage in the third. He had already beaten Ronny Markes before that fight.\n\n'
                'Miami gives Heiderman a chance to follow a career-defining result with another win '
                'in the same bracket. For Sowma, a win would move him one step closer to a '
                'tournament title. Daniel James and Tafon Nchukwi meet in the other heavyweight '
                'semifinal.'
            ),
            'sources': [
                ['Gamebred’s Miami Mayhem announcement',
                 'https://www.gamebredfc.com/events/miami-mayhem/'],
                ['Heiderman’s win over Anthony Smith',
                 'https://www.mmanews.com/article/anthony-smith-stopped-round-two-gamebred-bareknuckle'],
                ['Sowma’s Bellator win',
                 'https://www.mmafighting.com/2021/10/23/22742168/bellator-269-results-said-sowma-upset-against-vitaly-minakov-former-champ-suffers-broken-finger'],
            ],
        },
        'landon-quinones-elias-santos-gamebred-profile': {
            'published_at': '2026-12-05T03:55:55+00:00',
            'published_on': '2026-12-04',
            'type': 'Feature',
            'title': 'Landon Quiñones Brings a Third-Round Finish Into the Gamebred Semifinal',
            'summary': (
                'The former UFC lightweight stopped Elias Santos in October and draws Brandon Girtz '
                'in Miami.'
            ),
            'body': (
                'Landon Quiñones still had a finish in him in the third round of his Gamebred '
                'quarterfinal. His stoppage of Elias Santos put him in the lightweight semifinals, '
                'where he faces Brandon Girtz at Unlocked Wynwood on Dec. 11.\n\n'
                'Quiñones fought in the UFC in 2023 and 2024, with both appearances reaching the '
                'scorecards. The Santos result gives his Gamebred run a different milestone. He '
                'turned a fight that had already reached its last round into a stoppage and earned '
                'the chance to advance again in Miami.\n\n'
                'Girtz is coming off a decision win over Luis Palomino. Between that result and '
                'what Quiñones did against Santos, both men have recent tournament work late in '
                'fights. If Friday goes past the second round, the co-main event will still be on '
                'familiar ground for both.'
            ),
            'sources': [
                ['Gamebred’s Miami Mayhem announcement',
                 'https://www.gamebredfc.com/events/miami-mayhem/'],
                ['Miami Mayhem fight and quarterfinal notes',
                 'https://www.bthmedia.co.uk/post/gamebred-bareknuckle-mma-13'],
                ['Quiñones’s professional fight history',
                 'https://www.sherdog.com/fighter/Landon-Quinones-277891'],
            ],
        },
        'brandon-girtz-palomino-gamebred-semifinal': {
            'published_at': '2026-12-04T03:55:55+00:00',
            'published_on': '2026-12-03',
            'type': 'Feature',
            'title': 'Brandon Girtz Earned His Miami Semifinal the Long Way',
            'summary': (
                'A decision over Luis Palomino put the Bellator veteran across from Landon Quiñones '
                'on Dec. 11.'
            ),
            'body': (
                'Brandon Girtz needed all three rounds to get through the Gamebred lightweight '
                'quarterfinal. The Bellator veteran took a unanimous decision over Luis Palomino in '
                'October and now meets Landon Quiñones in the other lightweight semifinal at Miami '
                'Mayhem on Dec. 11.\n\n'
                'Before the Palomino bout, Girtz told Combat Press he was already looking at the '
                'opponents he might meet later in the bracket. His October win moved him into range '
                'of a possible matchup with Luis Peña. First he has to get through Quiñones, whose '
                'quarterfinal ended with a third-round stoppage.\n\n'
                'What makes the co-main event interesting is how both men earned it. Girtz has a '
                'full three-round win to build on, while Quiñones showed he can still finish late. '
                'Their semifinal will decide who faces Peña or Holobaugh.'
            ),
            'sources': [
                ['Gamebred’s Miami Mayhem announcement',
                 'https://www.gamebredfc.com/events/miami-mayhem/'],
                ['Miami Mayhem fight and quarterfinal notes',
                 'https://www.bthmedia.co.uk/post/gamebred-bareknuckle-mma-13'],
                ['Girtz’s pre-quarterfinal interview',
                 'https://combatpress.com/2026/09/brandon-girtz-talks-luis-palomino-gamebred-bareknuckle-mma-tournament/'],
            ],
        },
        'kurt-holobaugh-tournament-profile-gamebred': {
            'published_at': '2026-12-03T03:55:55+00:00',
            'published_on': '2026-12-02',
            'type': 'Feature',
            'title': 'Kurt Holobaugh Is One Win Away From Another Lightweight Final',
            'summary': (
                'The Ultimate Fighter 31 winner has submitted both Gamebred opponents ahead of his '
                'Dec. 11 meeting with Luis Peña.'
            ),
            'body': (
                'Kurt Holobaugh already knows what it takes to win a lightweight tournament on a '
                'big stage. In August 2023, he submitted Austin Hubbard in the second round at UFC '
                '292 to win The Ultimate Fighter 31. On Dec. 11 in Miami he can earn a place in '
                'another final by beating Luis Peña.\n\n'
                'His first two Gamebred appearances produced two second-round submissions. '
                'Holobaugh beat Lamar Brown in May and advanced past Jhonasky Sojo in October. The '
                'Sojo finish came by armbar. The result in Boston and those two Gamebred wins span '
                'two versions of MMA and three different opponents.\n\n'
                'For Friday’s main event, Holobaugh’s experience matters most if the fight lasts '
                'past the opening exchanges. Peña finished both of his tournament opponents early. '
                'Holobaugh has already shown he can work through a round and still create the '
                'finish in the next one.'
            ),
            'sources': [
                ['Gamebred’s Miami Mayhem announcement',
                 'https://www.gamebredfc.com/events/miami-mayhem/'],
                ['UFC 292 tournament final result',
                 'https://www.ufc.com/news/ufc-292-sterling-vs-omalley-results-highlights-winner-interviews-boston?language_content_entity=en'],
                ['Holobaugh’s Gamebred results',
                 'https://bareknuckletonight.com/events/fight-cards/gamebred-fc-miami-mayhem'],
            ],
        },
        'luis-pena-from-ufc-to-gamebred-final-four': {
            'published_at': '2026-12-02T03:55:55+00:00',
            'published_on': '2026-12-01',
            'type': 'Feature',
            'title': 'Luis Peña’s Road Back to a Main Event Runs Through Miami',
            'summary': (
                'The former UFC lightweight has won two Gamebred bouts by different methods on his '
                'way to the Dec. 11 semifinal.'
            ),
            'body': (
                'Luis Peña entered The Ultimate Fighter 27 as a lightweight prospect and left the '
                'UFC with five wins in eight appearances for the promotion. On Dec. 11, he '
                'headlines Gamebred’s Miami Mayhem against Kurt Holobaugh with a place in the '
                'lightweight World Grand Prix final on the line.\n\n'
                'Peña’s Gamebred run has already asked him to win in two ways. He submitted Carlos '
                'Alexandre in the opening round of the tournament in April. In his September '
                'quarterfinal, he stopped Rafael Alves in the first round. Both fights ended '
                'quickly, and the two results give Holobaugh more than one part of Peña’s game to '
                'account for.\n\n'
                'Miami is also a test of what Peña does when someone stays with him. Holobaugh has '
                'already won a televised lightweight tournament and has finished both of his '
                'Gamebred opponents. A win over him would give Peña his first trip to a Gamebred '
                'final.'
            ),
            'sources': [
                ['Gamebred’s Miami Mayhem announcement',
                 'https://www.gamebredfc.com/events/miami-mayhem/'],
                ['Peña’s UFC background',
                 'https://www.ufc.com/athlete/luis-pena?page=1'],
                ['Gamebred tournament results for Peña',
                 'https://bareknuckletonight.com/events/fight-cards/gamebred-fc-miami-mayhem'],
            ],
        },
    },
    'registry-8d78e936-ef17-4dcf-bc6d-0793f51f1e5b': {
        'rhys-santarsiero-38-second-knockout-dsmma-73': {
            'published_at': '2026-12-13T18:39:04+00:00',
            'published_on': '2026-12-13',
            'type': 'Fight recap',
            'title': 'Rhys Santarsiero Had the Shortest Night at the Showboat',
            'summary': 'Santarsiero stopped Andre Broomes in 38 seconds at Dead Serious MMA 73 in Atlantic City.',
            'body': (
                'Thirty-eight seconds was enough for Rhys Santarsiero. He knocked out Andre Broomes with a'
                ' punch in the first round Saturday at Dead Serious MMA 73, the quickest finish on the posted'
                ' Atlantic City card.'
                '\n\nThere were other fast finishes at the Showboat. Jacob Ramos submitted Clayton Cusson in 74'
                ' seconds, and Ibrahim Simreen finished Logan Noel before the first round ended. Santarsiero'
                " had the card's only recorded knockout."
            ),
        },
        'rivera-santarsiero-dsmma-73-recap': {
            'published_at': '2026-12-13T17:33:04+00:00',
            'published_on': '2026-12-13',
            'type': 'Event recap',
            'title': 'Jared Rivera Edges Nart Gokeh as Rhys Santarsiero Gets It Done in 38 Seconds',
            'summary': 'Rivera took a majority decision in Atlantic City, and Santarsiero scored the quickest finish on the posted Dead Serious MMA 73 card.',
            'body': (
                'Jared Rivera needed the judges. Rhys Santarsiero needed 38 seconds. Both left the Showboat Hotel with wins Saturday at Dead Serious MMA 73 in Atlantic City.'
                '\n\nRivera took a majority decision over Nart Gokeh after three rounds. Justin Rosario and Razohnn Gross Jr. also went the distance, with Rosario taking a unanimous decision over Mark Thacina and Gross doing the same against Ralph McLean.'
                '\n\nSantarsiero recorded the quickest finish on the posted card, knocking out Andre Broomes with a punch in the opening minute. Jacob Ramos needed just 1:14 to submit Clayton Cusson with a rear-naked choke. Ibrahim Simreen used the same hold to finish Logan Noel later in the first round.'
                '\n\nAshley Ikner picked up a TKO after Mary Kupp did not answer the bell for the second. Ben Bagbek had to wait considerably longer for his finish. He submitted Julian Rodriguez with a rear-naked choke at 2:57 of the third.'
            ),
        },
        'cabello-dimes-dead-serious-73': {
            'published_at': '2026-12-10T22:25:45+00:00',
            'published_on': '2026-12-10',
            'type': 'Card preview',
            'title': 'Gabriel Cabello Returns to the Showboat to Face Nezzar Dimes',
            'summary': (
                'The two featherweights appeared on the same Dead Serious card last year and now '
                'meet in Atlantic City.'
            ),
            'body': (
                'Gabriel Cabello and Nezzar Dimes fought separate opponents on the same Atlantic '
                'City card in October 2025. On Saturday, Dec. 12, they’re scheduled to meet each '
                'other in a professional featherweight bout at Dead Serious 73 at the Showboat '
                'Hotel.\n\n'
                'Cabello is still chasing his first documented professional win after bouts with '
                'Justin Rosario and Billy Van Dyke. His amateur run gives a fuller picture of the '
                'matchup. He stopped Blake Menard in the third round at Flex Fight Series 37 and '
                'submitted Corey Powell on another Flex card the following January.\n\n'
                'Cabello described the Showboat to FightPlan as the place where his journey began. '
                'For a fighter working through the transition from amateur cards to the '
                'professional ranks, the return gives that familiar venue another milestone to '
                'watch for. The promotion’s card is listed for Saturday evening.'
            ),
            'sources': [
                ['FightPlan fighter brief and confirmed matchup',
                 'https://fightplan.team/articles/gabriel-the-babe-cabello-returns-to-atlantic-city-for-dead-serious-73-against-nezzar-dimes'],
                ['Combat Registry event listing',
                 'https://combatreg.com/events/DSMMA-73:8d78e936-ef17-4dcf-bc6d-0793f51f1e5b'],
            ],
        },
    },
    'boxing-930427': {
        'frozen-fury-iii-yakima-local-boxing': {
            'published_at': '2026-12-10T22:25:45+00:00',
            'published_on': '2026-12-10',
            'type': 'Feature',
            'title': '509 Boxing Brings Frozen Fury III Back to Downtown Yakima',
            'summary': (
                'The USA Boxing-sanctioned show returns to Conquer Athletics on Saturday, Dec. 12.'
            ),
            'body': (
                'Frozen Fury III brings amateur boxing back to downtown Yakima on Saturday, Dec. '
                '12. Local host 509 Boxing Gym is staging the USA Boxing-sanctioned event at '
                'Conquer Athletics, 200 S. Front Street, according to the regional sanctioning '
                'calendar.\n\n'
                'Last year’s second edition gave Yakima’s young boxers the chance to compete in '
                'front of a hometown crowd. Local station KIMA covered the event and spoke with '
                'people around the gym about how those early bouts fit into a boxer’s development. '
                'A third edition gives local fans another chance to follow the gym’s work between '
                'the bigger tournaments.\n\n'
                'USA Boxing confirms the date and city. The regional calendar still lists the start '
                'time as to be announced, and an individual bout sheet was unavailable at '
                'publication.'
            ),
            'sources': [
                ['USA Boxing sanction listing',
                 'https://usaboxing.webpoint.us/wp15/Events2/ViewEvt-wp.php?EventID=930427'],
                ['Regional calendar and venue address',
                 'https://www.usaboxingoregon.org/usaboxingor-events/'],
                ['KIMA coverage of the prior edition',
                 'https://www.youtube.com/watch?v=-6Y1qaINeMI'],
            ],
        },
    },
    'registry-d084ae5c-7616-4610-b881-ef31183e5408': {
        'wanderley-quiroga-three-bouts-apfc-27': {
            'published_at': '2026-12-10T22:25:45+00:00',
            'published_on': '2026-12-10',
            'type': 'Card preview',
            'title': 'Wanderley and Quiroga Top a Sunday Card With Unbeaten Prospects to Follow',
            'summary': (
                'APFC 27 pairs Gabriel Wanderley with Álvaro Quiroga and puts Linzy Hudson and '
                'Isaiah Watkins against fellow winning pros in Milwaukee.'
            ),
            'body': (
                'Gabriel Wanderley and Álvaro Quiroga headline APFC 27 on Sunday, Dec. 13, at '
                'Landmark Credit Union Live in Milwaukee. The promotion lists Wanderley at 7–2 and '
                'Quiroga at 8–4. Wanderley’s published record includes six submission wins, while '
                'Quiroga comes off a third-round stoppage of Laureano Soria in August.\n\n'
                'Two bouts further down the card have unbeaten professionals facing opponents who '
                'already know how to win at this level. Linzy Hudson, listed at 5–0 by APFC, meets '
                '5–2 Jose Vasquez. Isaiah Watkins, listed at 3–0, faces 2–1 Kurvon Battle. Neither '
                'unbeaten fighter has as many professional appearances as the two men in the main '
                'event, but both get a useful year-end measure of their progress.\n\n'
                'The amateur lineup gives Milwaukee an earlier glimpse of the same climb. The '
                'promotion lists unbeaten Ethan Abram opposite the more experienced Rico Pérez. '
                'Doors open at 1:30 p.m. Central, with the show scheduled for 2:30 p.m.'
            ),
            'sources': [
                ['APFC official fight card',
                 'https://apfcmilwaukee.com/'],
                ['Wanderley’s bout history',
                 'https://fightodds.io/fights/gabriel-wanderley-vs-alvaro-quiroga-83922/breakdown'],
                ['Quiroga’s bout history',
                 'https://combat-edge.com/fighter/alvaro-quiroga-3451/'],
                ['Live Nation event schedule',
                 'https://www.livenation.com/event/vv1A6ZkfgGkeEYwEj/apfc-27-milwaukee-fight-night'],
            ],
        },
    },
    'registry-3c6c627f-4b6f-427d-accd-6a580d7a2eb2': {
        'lopes-lightweight-debut-oliveira-ufc-335': {
            'published_at': '2026-12-10T22:25:45+00:00',
            'published_on': '2026-12-10',
            'type': 'Card preview',
            'title': 'Diego Lopes Gets Charles Oliveira in His UFC Lightweight Debut',
            'summary': (
                'The former featherweight title challenger moves up to meet the BMF champion at UFC '
                '335 in Las Vegas.'
            ),
            'body': (
                'Diego Lopes makes his UFC lightweight debut against a fighter who spent years at '
                'the top of the division. On Saturday, Dec. 12, Lopes will challenge Charles '
                'Oliveira for the BMF belt at T-Mobile Arena in Las Vegas. It’s the main event of '
                'the UFC’s final card of 2026.\n\n'
                'Lopes has already fought twice for the featherweight championship, both times '
                'against Alexander Volkanovski. Now he has five rounds opposite a former '
                'lightweight champion who just used all five to beat Max Holloway at UFC 326. For '
                'Lopes, that makes Saturday an unusually high-profile first look at how he fits at '
                '155 pounds. For Oliveira, it’s a chance to end the year with another win over a '
                'fighter who has headlined UFC title cards.\n\n'
                'The card has a second fight scheduled for five rounds. Former middleweight and '
                'light heavyweight champion Alex Pereira meets Sergei Pavlovich at heavyweight in '
                'the co-main event. The UFC lists the main card for 6 p.m. Pacific.'
            ),
            'sources': [
                ['UFC matchup announcement',
                 'https://www.ufc.com/news/oliveira-defends-bmf-title-against-lopes-pereira-faces-pavlovich-ufc-335'],
                ['UFC fight-week guide',
                 'https://www.ufc.com/ufc-335-fight-week-guide'],
                ['Broadcaster’s main-card schedule',
                 'https://www.paramountpressexpress.com/paramount-plus/releases/?view=113692-ufc-335-oliveira-vs-lopes-streaming-live-on-paramount-from-t-mobile-arena-in-las-vegas-this-saturday-dec-12'],
            ],
        },
    },
    'ar-rdc-29': {
        'springdale-rdc-29-local-matchups': {
            'published_at': '2026-12-10T22:25:45+00:00',
            'published_on': '2026-12-10',
            'type': 'Card preview',
            'title': 'Two Announced Matchups to Track at RDC 29 in Springdale',
            'summary': (
                'Real Deal Championship has promoted Demetrius Osborne vs. Tyler Fleck and Wyatt '
                'Hanson vs. Stephen Schlotzhaur for Saturday.'
            ),
            'body': (
                'Real Deal Championship heads to Springdale on Saturday, Dec. 12. Two announced '
                'matchups offer a way into the RDC 29 card before the full running order is '
                'settled. The promotion has posted Demetrius Osborne against Tyler Fleck and Wyatt '
                'Hanson against Stephen Schlotzhaur.\n\n'
                'Hanson and Schlotzhaur were billed for an MMA bout at 200 pounds. The published '
                'announcement for Osborne and Fleck identifies the pairing and the date. Both are '
                'worth looking for on the final bout sheet, especially for fans following fighters '
                'who get fewer regional listings than the names at the top of the bill.\n\n'
                'The event is at the Northwest Arkansas Convention Center at 1420 S. 48th Street. '
                'The promoter’s ticket listing gives a 5 p.m. Central event time. The final bout '
                'order and individual walkout times may be set closer to the show.'
            ),
            'sources': [
                ['Real Deal Championship schedule',
                 'https://realdealchampionship.com/'],
                ['Promoter’s posted matchup announcements',
                 'https://www.gyms1.com/US/Little-Rock/102402125780780/Real-Deal-Championship'],
                ['Promoter’s ticket listing',
                 'https://www.eventbrite.com/e/rdc-29-fight-night-tickets-2003799620606'],
            ],
        },
    },
    'co-colorado-combat-club-35': {
        'rego-natividad-colorado-combat-club-35': {
            'published_at': '2026-12-09T21:37:43+00:00',
            'published_on': '2026-12-09',
            'type': 'Card preview',
            'title': 'Alex Rego and Jimi Natividad Meet at Colorado Combat Club 35',
            'summary': (
                'Two professional flyweights with regional experience meet in Westminster on '
                'Dec. 18.'
            ),
            'body': (
                'Alex Rego and Jimi Natividad are scheduled to meet in a professional '
                'flyweight bout when Colorado Combat Club returns to the Rodeo Convention '
                'Center in Westminster on Friday, Dec. 18. Both bring experience from outside '
                'the promotion to a card that mixes professional and amateur bouts.\n\n'
                'Rego has already fought for Colorado Combat Club. He went three rounds with '
                'Mario Suazo at CCC 27 last December and lost a decision. Natividad, also '
                'listed as Jhimuel Natividad, fought Oscar Garcia Jr. on a RUF MMA card in '
                'February and lost by first-round TKO. Westminster gives both flyweights a '
                'chance to get back in the win column on a card that also pairs Tyree '
                'Woolfolk and Dalton Quintana at 125 pounds.\n\n'
                'The card also has an amateur lightweight title fight between Elijah Peck and '
                'Bruno Nicoletti. For fans following the smaller weight classes, Rego and '
                'Natividad offer a look at the professional side of a card with prospects at '
                'several stages of their careers.'
            ),
            'sources': [
                ['Event tickets and venue',
                 'https://www.purplepass.com/events/388453-colorado-combat-club-35-dec-18th-2026'],
                ['Rego’s bout history',
                 'https://mmastock.com/fighter/alex-rego'],
                ['Natividad’s bout history',
                 'https://www.clinchteam.com/en/player/natividad-jhimuel-uCs0uXcQ6dyx'],
                ['Announced flyweight pairings',
                 'https://fightplan.team/articles/colorado-combat-club-35-mountains-mayhem-and-a-massive-december-18-fight-card'],
            ],
        },
        'peck-nicoletti-colorado-combat-club-35': {
            'published_at': '2026-12-09T21:37:43+00:00',
            'published_on': '2026-12-09',
            'type': 'Card preview',
            'title': 'Elijah Peck and Bruno Nicoletti Fight for the Vacant Amateur Lightweight Belt',
            'summary': (
                'Peck and unbeaten Nicoletti meet for the vacant amateur lightweight title.'
            ),
            'body': (
                'Colorado Combat Club has a vacant amateur lightweight championship to fill '
                'on Dec. 18. Elijah Peck meets Bruno Nicoletti for the belt at Colorado '
                'Combat Club 35 in Westminster. The published lineup credits Peck with a 3–1 '
                'amateur record and Nicoletti with a 2–0 start.\n\n'
                'Peck has four amateur MMA appearances behind him going into the title fight. '
                'Nicoletti has competed in both MMA and Brazilian jiu-jitsu, with tournament '
                'results listed by the International Brazilian Jiu-Jitsu Federation. The two '
                'records tell different parts of the story. Peck has more time in amateur '
                'MMA, while Nicoletti has competition experience outside the cage as well.\n\n'
                'Their title fight sits on the same card as professional flyweight bouts '
                'featuring Alex Rego and Jimi Natividad, and Tyree Woolfolk and Dalton '
                'Quintana. The show is at the Rodeo Convention Center.'
            ),
            'sources': [
                ['Colorado Combat Club 35 lineup',
                 'https://fightplan.team/articles/colorado-combat-club-35-mountains-mayhem-and-a-massive-december-18-fight-card'],
                ['Peck fighter brief',
                 'https://fightplan.team/articles/elijah-peck-colorado-combat-club-lightweight-championship-opportunity-awaits'],
                ['Nicoletti’s IBJJF results',
                 'https://ibjjf.com/athletes/bruno-nicoletti'],
            ],
        },
    },
    'co-young-guns-boxing-2026-12-17': {
        'ochoa-salazar-six-rounds-young-guns': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Malikah Salazar Brings an Unbeaten Record to the Young Guns Undercard',
            'summary': (
                'The 4–0 boxer is booked for six rounds with Brady Ochoa in Colorado Springs.'
            ),
            'body': (
                'The Young Guns main event is built around Troy Nash’s Colorado Springs homecoming. The '
                'matchup I’d get to Norris Penrose Event Center early for is Brady Ochoa against Malikah '
                'Salazar. Ochoa comes in 9–1–1. Salazar is 4–0 and gets a six-round fight at 140 pounds '
                'against someone who has been through more than twice as many professional bouts.\n\n'
                'Cristian Escobedo brings another unbeaten record to the Dec. 17 undercard against '
                'Wilfred Hall. Promoters can put an unbeaten boxer in a fight that asks very little of '
                'them. This card has a couple of spots where the record actually tells you why the '
                'matchup is interesting.'
            ),
        },
        'troy-nash-colorado-springs-homecoming': {
            'published_at': '2026-12-09T21:37:43+00:00',
            'published_on': '2026-12-09',
            'type': 'Card preview',
            'title': 'Troy Nash Brings His Unbeaten Record Home to Colorado Springs',
            'summary': (
                'The unbeaten Colorado Springs boxer makes his hometown professional debut on '
                'Dec. 17.'
            ),
            'body': (
                'Troy Nash has boxed at Madison Square Garden. On Thursday, Dec. 17, the '
                '21-year-old will fight in Colorado Springs for the first time as a '
                'professional. He enters at 8–0 and is listed opposite Adan Gonzales at the '
                'Norris Penrose Event Center.\n\n'
                'One of Nash’s eight wins came over Bryan Nabor Rodriguez in Nevada in April. '
                'That bout went eight rounds and ended by majority decision. Nash told KKTV '
                'he is aiming for his first stoppage win since December 2024. He also plans '
                'to walk out to a song that reminds him of a cousin who died several years '
                'ago.\n\n'
                'Gonzales is listed as the opponent for the Young Guns Pro Boxing Showcase. '
                'The local booking brings Nash back after a year in which he appeared on the '
                'first Zuffa Boxing show and boxed in New York. His next audience includes '
                'the people who followed him before those cards.'
            ),
            'sources': [
                ['KKTV interview with Nash',
                 'https://www.kktv.com/undefeated-boxer-troy-nash-continues-training-ahead-of-colorado-springs-fight'],
                ['Nash–Gonzales listing',
                 'https://fightannex.com/en/fights/2026-12-17-troy-nash-vs-adan-gonzales'],
                ['Nevada commission result',
                 'https://www.boxing.nv.gov/siteassets/results2/2026-results/04-05-26_Boxing_REDACTED.pdf#page=2'],
            ],
        },
    },
    'boxing-931486': {
        'colorado-state-silver-gloves-windsor-guide': {
            'published_at': '2026-12-09T21:37:43+00:00',
            'published_on': '2026-12-09',
            'type': 'Event guide',
            'title': 'Colorado’s State Silver Gloves Come to Windsor',
            'summary': (
                'The state tournament runs Dec. 18–20 in Windsor, with separate matched bouts '
                'on the program.'
            ),
            'body': (
                'Colorado’s State Silver Gloves tournament runs Dec. 18–20 at Centennial '
                'Leasing & Sales in Windsor. USA Boxing lists the tournament for boxers ages '
                '8 through 17. The event also allows matched bouts for other ages as a '
                'separate part of the weekend.\n\n'
                'That distinction matters when reading the final program. Tournament bouts '
                'belong to the Silver Gloves draws. A matched bout gives two boxers a contest '
                'on the same weekend without placing them in one of those draws. Fans looking '
                'for a particular club or boxer should check the session schedule when it is '
                'posted, since the sanction listing gives the tournament dates rather than '
                'individual ring times.\n\n'
                'The Windsor tournament follows Troy Nash’s Dec. 17 professional homecoming '
                'in Colorado Springs. For fans who want to see where local boxers get their '
                'first competition experience, the two events offer different sides of the '
                'sport within the same week.'
            ),
            'sources': [
                ['USA Boxing’s Windsor event notice',
                 'https://usaboxing.webpoint.us/wp15/Events2/ViewEvt-wp.php?EventID=931486'],
                ['Nash’s Colorado Springs event',
                 'https://www.kktv.com/undefeated-boxer-troy-nash-continues-training-ahead-of-colorado-springs-fight'],
            ],
        },
    },
    'ga-nfc-195': {
        'nfc-195-battery-atlanta-january-guide': {
            'published_at': '2026-12-09T21:37:43+00:00',
            'published_on': '2026-12-09',
            'type': 'Event guide',
            'title': 'NFC 195 Is Set for Jan. 22 at The Battery Atlanta',
            'summary': (
                'National Fighting Championship returns to The Battery on Jan. 22. '
                'Fights start at 6 p.m. Eastern.'
            ),
            'body': (
                'National Fighting Championship returns to Live! at The Battery Atlanta on '
                'Friday, Jan. 22, for NFC 195. Doors open at 5 p.m. Eastern.\n\n'
                'The same venue hosted NFC 194 in November. Flyweight Shameek Harvey '
                'submitted C.J. Hamilton in the second round of that main event, and Pablo '
                'Hernandez stopped Ben Rainwater in the first round of another flyweight '
                'bout. Kyle Zimick also took a unanimous bantamweight decision over Akeem '
                'Bashir. Those results give returning fans a reference point for where the '
                'promotion left off in Atlanta.\n\n'
                'The first fight is scheduled for 6 p.m. Eastern. NFC is advertising '
                'MMA, Muay Thai and K-1 rules bouts on the same bill.'
            ),
            'sources': [
                ['NFC 195 fight card', 'https://www.nfcfighting.com/nfc195'],
                ['NFC 195 event listing',
                 'https://www.freshtix.com/events/nfc-january-22-live-at-the-battery-atlanta'],
                ['NFC promotion calendar',
                 'https://www.nfcfighting.com/'],
                ['NFC 194 results',
                 'https://www.sherdog.com/events/NFC-194-National-Fighting-Championship-194-115590'],
            ],
        },
    },
    'ga-nfc-194': {
        'harvey-mang-nfc-194-atlanta-results': {
            'published_at': '2026-12-09T21:37:43+00:00',
            'published_on': '2026-12-09',
            'type': 'Report',
            'title': 'Shameek Harvey and Bruce Mang Left NFC 194 With Different Kinds of Finishes',
            'summary': (
                'Shameek Harvey won by submission and Bruce Mang stopped Anthony Angell in '
                'the fourth at The Battery.'
            ),
            'body': (
                'Shameek Harvey finished C.J. Hamilton in the second round of the NFC 194 '
                'main event at The Battery Atlanta on Nov. 13. The flyweight won by '
                'arm-triangle submission at 3:16. National Fighting Championship lists Harvey '
                'as its professional flyweight champion.\n\n'
                'Bruce Mang had to go into the fourth round in the featherweight title bout '
                'earlier that night. He stopped Anthony Angell 22 seconds into the round. It '
                'was the latest finish on a card where fellow flyweight Pablo Hernandez '
                'stopped Ben Rainwater in the first and bantamweight T.J. Holt stopped James '
                'Agee late in the third.\n\n'
                'The results made NFC 194 a night worth remembering at two weights. Harvey '
                'closed the flyweight main event by submission, while Mang’s championship '
                'bout was the only listed contest that reached a fourth round. NFC returns to '
                'The Battery for its next announced Atlanta show in January.'
            ),
            'sources': [
                ['NFC 194 full results',
                 'https://www.sherdog.com/events/NFC-194-National-Fighting-Championship-194-115590'],
                ['NFC champions',
                 'https://www.nfcfighting.com/nfcchampions'],
                ['NFC schedule',
                 'https://www.nfcfighting.com/'],
            ],
        },
    },
    'ga-ennis-kelly-2027-02-27': {
        'josh-kelly-ibf-road-to-jaron-ennis-atlanta': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Josh Kelly Brings the Belt He Took From Murtazaliev to Atlanta',
            'summary': (
                'Kelly’s route to a three-belt fight with Jaron Ennis started with a difficult title '
                'assignment of his own.'
            ),
            'body': (
                'Josh Kelly was already willing to take a fight plenty of people thought was a bad idea. '
                'He challenged Bakhram Murtazaliev for the IBF super-welterweight title and came out with '
                'the belt. That’s the belt he brings to State Farm Arena on Feb. 27 against Jaron Ennis.\n\n'
                'Ennis has the WBA and WBO titles after stopping Xander Zayas. Kelly’s last title '
                'assignment and Ennis’ win over Zayas give Atlanta two very different fights to look back '
                'on before the first bell. Kelly has already shown he can stick to a plan against a '
                'champion who looks dangerous on paper. Ennis will make him do it against an opponent who '
                'can change the terms of the fight from round to round.'
            ),
        },
        'ennis-kelly-atlanta-world-title-unification': {
            'published_at': '2026-12-09T21:37:43+00:00',
            'published_on': '2026-12-09',
            'type': 'Card preview',
            'title': 'Jaron Ennis and Josh Kelly Bring Three World Belts to Atlanta',
            'summary': (
                'Ennis and Kelly meet for the WBA, WBO and IBF belts at 154 pounds on Feb. '
                '27.'
            ),
            'body': (
                'Jaron “Boots” Ennis and Josh Kelly will meet on Saturday, Feb. 27, at State '
                'Farm Arena in Atlanta. Ennis brings the WBA and WBO super-welterweight '
                'belts, and Kelly brings the IBF belt. The winner will hold three of the four '
                'major titles at 154 pounds.\n\n'
                'Ennis moved up after unifying two belts at welterweight. At 154, he stopped '
                'Xander Zayas in the seventh round in Brooklyn to become a unified champion '
                'in a second division. Matchroom lists the Philadelphia fighter at 36–0 with '
                '32 knockouts.\n\n'
                'Kelly took the IBF title from Bakhram Murtazaliev in Newcastle, then '
                'defended against Caoimhin Agyarko in Saudi Arabia. The Atlanta fight brings '
                'the 2016 British Olympian back to the United States, where he has previously '
                'boxed in New York and Arizona. Matchroom lists the U.S. broadcast on TNT, '
                'truTV and DAZN.'
            ),
            'sources': [
                ['Matchroom fight announcement and fighter records',
                 'https://www.matchroomboxing.com/news/boots-kelly-meet-in-unification-blockbuster-on-feb-27-in-atlanta/'],
                ['State Farm Arena ticket listing',
                 'https://www.ticketmaster.com/matchroom-boxing-usa-vs-jaron-ennis-atlanta-02-27-2027/event/0E00656DEA6747A5'],
            ],
        },
    },
    'boxing-754936': {
        'buddy-davis-invitational-atlanta-guide': {
            'published_at': '2026-12-09T21:37:43+00:00',
            'published_on': '2026-12-09',
            'type': 'Event guide',
            'title': 'The Buddy Davis Invitational Brings Amateur Boxing to Atlanta in February',
            'summary': (
                'Atlanta hosts two days of amateur boxing at Anderson Park Gymnasium on Feb. '
                '6–7.'
            ),
            'body': (
                'Atlanta’s Buddy Davis Invitational runs Feb. 6–7 at Anderson Park Gymnasium, '
                'according to USA Boxing. The two-day tournament is open to Georgia boxers '
                'and other USA Boxing members. The public listing gives a Saturday noon '
                'opening for the event and a Sunday evening close.\n\n'
                'The invitational offers an amateur card in the same month that Atlanta hosts '
                'a professional world-title unification between Jaron Ennis and Josh Kelly. '
                'At the invitational, the pairings and session schedule are the details to '
                'check before heading out. The sanction listing establishes the weekend, '
                'while the final program will show when each division is due in the ring.\n\n'
                'For fans who follow local gyms, an open invitational offers a chance to see '
                'Georgia boxers against entrants from other clubs. The event falls three '
                'weeks before the State Farm Arena show, giving Atlanta two separate boxing '
                'dates in February.'
            ),
            'sources': [
                ['USA Boxing’s Buddy Davis Invitational listing',
                 'https://usaboxing.webpoint.us/wp15/Events2/ViewEvt-wp.php?EventID=754936'],
                ['Matchroom’s February Atlanta announcement',
                 'https://www.matchroomboxing.com/news/boots-kelly-meet-in-unification-blockbuster-on-feb-27-in-atlanta/'],
            ],
        },
    },
    'nj-cffc-163': {
        'xhelal-lleshi-moshe-aladi-unified-title-cffc-163': {
            'published_at': '2026-12-22T18:38:19+00:00',
            'published_on': '2026-12-22',
            'type': 'Event recap',
            'title': 'The Fight Cage Fury Waited Three Months For Went to a Split Decision',
            'summary': (
                'Xhelal Lleshi edged Moshe Aladi after five rounds. The flyweight division finally has one '
                'champion and a case for a rematch.'
            ),
            'body': (
                'Moshe Aladi and Xhelal “Jerry” Lleshi were supposed to fight in September. Aladi '
                'withdrew, Lleshi beat Erik Calvert for an interim title, and Cage Fury carried two '
                'flyweight champions into December. In Atlantic City, it took all five rounds and a split '
                'decision to get back to one.\n\n'
                'Lleshi beat Aladi at CFFC 163 on Dec. 19. What started as a title defense became the '
                'fight that unified the division. Lleshi went from holding the promotion’s NextGen belt to '
                'winning its interim pro title and then the unified championship.\n\n'
                'A split decision gives Aladi a straightforward argument if he wants another shot. Cage '
                'Fury can also let Lleshi start his reign against someone who has spent the last three '
                'months waiting for this matchup to clear. The division goes in two different directions '
                'depending on which bout the promotion books.\n\n'
                'There’s a good question for both fighters in the meantime. Lleshi finally got the fight '
                'that had been delayed. Does he feel like five rounds settled it, and does Aladi agree? '
                'Their answers would make the next booking easier to read.'
            ),
        },
        'dante-rivera-hall-of-fame-lleshi-cffc-163': {
            'published_at': '2026-12-13T03:55:00+00:00',
            'published_on': '2026-12-12',
            'scheduled': True,
            'type': 'Feature',
            'title': 'Dante Rivera Gets His Hall of Fame Night Before Lleshi Fights for the Belt',
            'summary': (
                'Cage Fury will honor Rivera, Bill Algeo and Jared Gordon in Atlantic City the night'
                ' before CFFC 163.'
            ),
            'body': (
                'Dante Rivera is set to be inducted into Cage Fury’s Hall of Fame on Friday, Dec. 18. The'
                ' next night, one of the fighters from his gym, Jerry Lleshi, is booked to face Moshe'
                ' Aladi for the unified flyweight title in the same Atlantic City hotel.'
                '\n\nCage Fury is inducting Rivera alongside Bill Algeo and Jared Gordon at the Hard Rock. In'
                ' announcing its class, the promotion pointed to Rivera’s work in the corners of Luke'
                ' Fernandez, Nick Galanti and Eric Nolan, all of whom went on to the UFC. Lleshi came'
                ' through Rivera’s gym and won Cage Fury’s NextGen title before becoming its interim'
                ' professional flyweight champion.'
                '\n\nSaturday is a chance to see someone from Rivera’s current team try to take the next'
                ' step. For fans who know the names on the Hall of Fame program, seeing Lleshi fight at'
                ' CFFC 163 is a reason to make it a two-night visit.'
            ),
            'reader_links': [
                ['Cage Fury Hall of Fame announcement',
                 'https://cffc.tv/news/2026/11/13/cage-fury-fighting-championships-reveals-cffc-hall-of-fame-class-of-2026-bill-algeo-jared-gordon-dante-rivera'],
                ['CFFC 163 title bout announcement',
                 'https://cffc.tv/news/2026/10/16/tickets-on-sale-now-for-cffc-162-hard-rock-hotel-casino-bristol-cffc-163-hard-rock-hotel-casino-atlantic-city'],
            ],
        },
        'aladi-lleshi-flyweight-unification-cffc-163': {
            'published_at': '2026-12-13T02:55:00+00:00',
            'published_on': '2026-12-12',
            'scheduled': True,
            'type': 'Card preview',
            'title': 'Aladi and Lleshi Finally Meet to Settle Cage Fury’s Flyweight Title',
            'summary': (
                'A September withdrawal led to an interim championship. Now both CFFC flyweight belt'
                ' holders are set to meet on Dec. 19.'
            ),
            'body': (
                'Moshe Aladi and Jerry Lleshi were supposed to fight in September. Aladi withdrew three'
                ' weeks before CFFC 161, and Erik Calvert stepped in to face Lleshi for an interim'
                ' flyweight belt. Lleshi now holds that belt. The original matchup is back on for Dec. 19'
                ' at CFFC 163 in Atlantic City.'
                '\n\nCage Fury lists Aladi as its flyweight champion and Lleshi as its interim champion. Both'
                ' men enter at 6–1 according to the promotion. Lleshi has already held the promotion’s'
                ' NextGen belt, and the September booking was his first chance at a professional CFFC'
                ' title.'
                '\n\nCage Fury has booked three professional title bouts at Hard Rock Live at Etess Arena.'
                ' This is the one that began as a title defense and came back as a unification fight.'
            ),
            'reader_links': [
                ['CFFC 163 announcement',
                 'https://cffc.tv/news/2026/10/16/tickets-on-sale-now-for-cffc-162-hard-rock-hotel-casino-bristol-cffc-163-hard-rock-hotel-casino-atlantic-city'],
                ['CFFC 161 announcement',
                 'https://cffc.tv/news/2026/9/7/cffc-161-preview-jerry-lleshi-erik-calvert-bid-for-interim-flyweight-gold-close-out-stacked-lineup-rockford'],
                ['Current Cage Fury champions',
                 'https://cffc.tv/champions'],
            ],
        },
        'bobe-blockhus-cffc-163-atlantic-city': {
            'published_at': '2026-12-09T21:37:43+00:00',
            'published_on': '2026-12-09',
            'type': 'Card preview',
            'title': 'Christian Bobe and Michael Blockhus Fight for Featherweight Gold in Atlantic City',
            'summary': (
                'A former amateur MMA champion meets a Minnesota college wrestler for the '
                'Cage Fury featherweight belt.'
            ),
            'body': (
                'Christian Bobe went three rounds with Adamu Isah in August and won a '
                'unanimous decision at CFFC 159. His next Cage Fury booking is a '
                'featherweight title fight against Michael Blockhus on Saturday, Dec. 19, at '
                'Hard Rock Hotel & Casino in Atlantic City.\n\n'
                'Bobe was already familiar with the regional title scene before turning '
                'professional. He won an amateur featherweight belt with Art of War and has '
                'competed in submission grappling. Blockhus came through college wrestling at '
                'Minnesota after winning three Iowa high school state championships. The '
                'Atlantic City fight brings together two athletes whose paths into '
                'professional MMA included serious competition outside it.\n\n'
                'The featherweight bout is part of a CFFC 163 card that also features title '
                'matches at bantamweight and flyweight. Cage Fury lists the event at Hard '
                'Rock Live at Etess Arena.'
            ),
            'sources': [
                ['Cage Fury’s CFFC 163 lineup',
                 'https://cagefury.squarespace.com/tickets/cage-fury-163-december-19-2026-hard-rock-casino-atlantic-city-mma-fights-show-fan-experience'],
                ['Bobe’s professional record',
                 'https://www.sherdog.com/fighter/Christian-Bobe-322319'],
                ['Bobe’s grappling profile',
                 'https://bjj.space/people/christian-bobe'],
                ['Blockhus’s Minnesota wrestling biography',
                 'https://gophersports.com/sports/wrestling/roster/michael-blockhus/21834'],
            ],
        },
        'seibert-fischer-cffc-163-atlantic-city': {
            'published_at': '2026-12-09T21:37:43+00:00',
            'published_on': '2026-12-09',
            'type': 'Card preview',
            'title': 'Lucas Seibert Puts His Cage Fury Momentum on the Line Against Greg Fischer',
            'summary': (
                'Cage Fury bantamweight champion Lucas Seibert meets Greg Fischer at Hard '
                'Rock on Dec. 19.'
            ),
            'body': (
                'Lucas Seibert won the interim CFFC bantamweight title in April by stopping '
                'Sebastian Ruiz in the opening round in Philadelphia. Cage Fury now lists '
                'Seibert as its bantamweight champion. He faces Greg Fischer on Dec. 19 at '
                'CFFC 163 in Atlantic City.\n\n'
                'Fischer has already shown he can win in Cage Fury. He took a unanimous '
                'decision over Ricardo Fuentes at CFFC 116 and has since added a submission '
                'win over Mo Miller at FightWorld 44. Seibert’s title win came quickly. '
                'Fischer’s finish of Miller came in the third round, after more than two full '
                'rounds of work.\n\n'
                'Their fight is one of three professional title matchups on the Hard Rock '
                'card. The same show has Christian Bobe against Michael Blockhus at '
                'featherweight and Moshe Aladi against Xhelal Lleshi in a flyweight '
                'unification bout.'
            ),
            'sources': [
                ['Official card',
                 'https://cagefury.squarespace.com/tickets/cage-fury-163-december-19-2026-hard-rock-casino-atlantic-city-mma-fights-show-fan-experience'],
                ['CFFC champions',
                 'https://cffc.tv/champions'],
                ['Seibert’s interim title result',
                 'https://cffc.tv/news/2026/4/18/cffc-153-results-lucas-seibert-makes-quick-work-of-sebastian-ruiz-to-claim-interim-title-calls-for-contender-series-invite'],
                ['Fischer’s fight history',
                 'https://fightrec.com/fighters/gr/greg-fischer.html'],
            ],
        },
    },
    'boxing-930479': {
        'hard-knox-club-team-gladiator-forked-river': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Feature',
            'title': 'Three Hard Knox Boxers Were on the Call Sheet for Forked River',
            'summary': (
                'The visiting gym announced Ryan Rinn, Jason Furloug and Jeremiah Robinson for Team '
                'Gladiator’s December show.'
            ),
            'body': (
                'The matchup on the public list for Seasons Beatings was Jahzair Williams from Adam & Eve '
                'Boxing Clinic against Michael Edwards from Parabellum Boxing. Team Gladiator’s Dec. 12 '
                'card at Gladiator Gym had another group making the trip. I Believe / Hard Knox Boxing '
                'Academy announced Ryan Rinn, Jason Furloug and Jeremiah Robinson for the Forked River '
                'show.\n\n'
                'That adds some context to a small amateur card with little public bout-by-bout coverage. '
                'Supporters who came for Williams or Edwards also had a chance to see names from another '
                'New Jersey gym. Results for the Hard Knox boxers weren’t available in the public '
                'listing, but the club’s announcement tells us which names it sent to the show.'
            ),
        },
        'williams-edwards-forked-river-seasons-beatings': {
            'published_at': '2026-12-09T21:37:43+00:00',
            'published_on': '2026-12-09',
            'type': 'Card preview',
            'title': 'Jahzair Williams and Michael Edwards Meet on Forked River Amateur Card',
            'summary': (
                'The 125-pound amateurs meet on Team Gladiator’s Dec. 12 card in Forked '
                'River.'
            ),
            'body': (
                'Jahzair Williams of Adam & Eve Boxing Clinic meets Michael Edwards of '
                'Parabellum Boxing on Saturday, Dec. 12, at Team Gladiator’s Seasons Beatings '
                'show in Forked River. The published amateur bout sheet lists both at 125 '
                'pounds.\n\n'
                'Williams has logged 19 contests on the sheet, with 13 wins. Edwards is '
                'listed at 9–1. Both have won enough amateur bouts to bring experience into '
                'this pairing, though Williams has nearly twice as many listed outings. The '
                'card also pairs Team Gladiator teammates Damien Wright and Nick Murdoch, '
                'giving the host gym an unusual matchup between boxers from the same club.\n\n'
                'The show lists a 1 p.m. Eastern start. The posted card includes boxers from '
                'New Jersey and visiting clubs, giving fans several chances to see how local '
                'fighters fare against opponents outside their gyms.'
            ),
            'sources': [
                ['Sanctioned event and announced bout sheet',
                 'https://www.matchmyboxer.com/bout_sheet/5148'],
            ],
        },
    },
    'nj-brick-city-fight-night-8': {
        'brick-city-fight-night-8-newark-guide': {
            'published_at': '2026-12-09T21:37:43+00:00',
            'published_on': '2026-12-09',
            'type': 'Event guide',
            'title': 'Brick City Fight Night Returns to Newark’s Robert Treat Hotel',
            'summary': (
                'Rising Star returns to the Robert Treat Hotel on Jan. 30 after its November '
                'Newark show.'
            ),
            'body': (
                'Rising Star Promotions has booked Brick City Fight Night Round 8 for '
                'Saturday, Jan. 30, at Newark’s Robert Treat Hotel. It follows a November '
                'show at the same hotel that featured Newark’s Keith Colon in the main event.\n\n'
                'One of the most closely contested bouts on that November card belonged to '
                'Gabriel Gerena and Rani Jalomo. Gerena won an eight-round majority decision, '
                'moving to 10–1 according to Canvas Culture Media. A majority decision means '
                'two judges had Gerena ahead and the third scored it even. The result gives '
                'Newark fans a recent example of the kind of competitive regional fight the '
                'series can deliver.\n\n'
                'Rising Star has announced the January date and venue. The next update to '
                'watch for is the bout sheet, which will identify the headliner and the local '
                'prospects booked for Round 8.'
            ),
            'sources': [
                ['Rising Star’s January announcement',
                 'https://www.rspboxing.com/'],
                ['November Newark card and Gerena result',
                 'https://www.canvasculturemedia.com/news'],
            ],
        },
    },
    'oh-penguin-city-13': {
        'armstrong-miller-penguin-city-13-youngstown': {
            'published_at': '2026-12-09T21:37:43+00:00',
            'published_on': '2026-12-09',
            'type': 'Card preview',
            'title': 'Wes Armstrong and Noah Miller Headline Youngstown’s Penguin City 13',
            'summary': (
                'Armstrong and Miller headline the Dec. 12 Youngstown card with the amateur '
                'heavyweight belt at stake.'
            ),
            'body': (
                'Wes Armstrong and Noah Miller meet for the Made Men Promotions amateur '
                'heavyweight title on Saturday, Dec. 12. Their bout headlines Penguin City 13 '
                'at Penguin City Brewing Company in Youngstown.\n\n'
                'Armstrong discussed the weight loss that preceded his start in MMA on the '
                'Ohio-based podcast Forged in Ohio earlier this year. His amateur record '
                'includes a submission win over Alfred Danso at American Fight Promotions. A '
                'title in Youngstown would give him a new milestone in a career that has '
                'already produced wins by submission, stoppage and decision.\n\n'
                'Made Men has booked two belts on the same show. Before the heavyweights '
                'headline, Zavier Banks and Marlon Ridley meet for the amateur light '
                'heavyweight title. Combat Sports Now lists the live broadcast for 7 p.m. '
                'Eastern.'
            ),
            'sources': [
                ['Made Men broadcast card',
                 'https://combatsportsnow.com/event/live-mma-at-penguin-city-brewing-company-13'],
                ['Forged in Ohio interview with Armstrong',
                 'https://music.amazon.co.uk/podcasts/94be5192-a4fa-45f3-ae6a-04cce1288a79/episodes/14eaf78f-44b7-4564-affd-b224fe74bb1d/forged-in-ohio-wesley-armstrong'],
                ['Armstrong’s amateur fight record',
                 'https://www.sherdog.com/fighter/Wesley-Armstrong-472536'],
            ],
        },
        'banks-ridley-penguin-city-13-youngstown': {
            'published_at': '2026-12-09T21:37:43+00:00',
            'published_on': '2026-12-09',
            'type': 'Card preview',
            'title': 'Zavier Banks and Marlon Ridley Meet for the Amateur Light Heavyweight Title',
            'summary': (
                'Banks and Ridley are scheduled for the amateur light heavyweight title on '
                'Dec. 12.'
            ),
            'body': (
                'Zavier Banks and Marlon Ridley get the co-main event at Penguin City 13 on '
                'Dec. 12. Made Men Promotions has matched them for its amateur light '
                'heavyweight title on the Youngstown card.\n\n'
                'Banks earned a first-round TKO over Dillon Hill on a Michigan card in '
                'January. Michigan’s commission recorded the finish at 1:38. Ridley has a win '
                'over Kevin Dziubek on his amateur record from a Made Men show in Morgantown, '
                'West Virginia, giving him experience with the promotion before this title '
                'booking.\n\n'
                'The two 205-pounders are scheduled to fight before Wes Armstrong and Noah '
                'Miller meet for the amateur heavyweight championship. The co-main is its own '
                'title fight, giving the amateur light heavyweights a featured spot on the '
                'regional card.'
            ),
            'sources': [
                ['Official broadcast card',
                 'https://combatsportsnow.com/event/live-mma-at-penguin-city-brewing-company-13/fight-card'],
                ['Michigan commission results for Banks',
                 'https://www.michigan.gov/lara/-/media/Project/Websites/lara/ucc/2026-Event-results/Event-Results-11026_Redacted.pdf#page=2'],
                ['Ridley’s amateur history',
                 'https://www.sherdog.com/fighter/Marlon-Ridley-458357'],
            ],
        },
    },
    'oh-night-to-remember-iii': {
        'mason-brothers-westlake-night-to-remember-iii': {
            'published_at': '2026-12-09T21:37:43+00:00',
            'published_on': '2026-12-09',
            'type': 'Card preview',
            'title': 'Three Mason Brothers Are Billed for Westlake’s A Night to Remember III',
            'summary': (
                'Amir, Ibrahim and Adel Mason are billed in three divisions on the Dec. 11 '
                'Westlake card.'
            ),
            'body': (
                'Newhouse Boxing and Mason Brothers Boxing bring professional boxing to '
                'LaCentre in Westlake on Friday, Dec. 11. The advertised lineup includes '
                'three members of the Mason family, with Amir, Ibrahim and Adel Mason listed '
                'in three different divisions.\n\n'
                'The event listing has Amir at 4–1 with three knockouts at welterweight. '
                'Ibrahim is listed at 3–0 with all three wins by stoppage at super '
                'featherweight. Adel is listed at 3–0 with two stoppages at featherweight. '
                'The show also lists Gavin Richard, who won his pro debut by first-round '
                'knockout in Toledo.\n\n'
                'The ticket listing advertises up to ten professional bouts and lists the '
                'event from 5:30 p.m. Eastern. The draw for Cleveland-area fans is a chance '
                'to see fighters from the same family compete at several weights on one '
                'night.'
            ),
            'sources': [
                ['Promoter’s event and fighter listings',
                 'https://www.eventbrite.com/e/a-night-to-remember-iii-professional-boxing-at-lacentre-westlake-tickets-2002303382317'],
                ['News 5 Cleveland’s Mason family profile',
                 'https://www.news5cleveland.com/news/local-news/cleveland-siblings-find-success-in-boxing-making-hometown-pro-debut-this-weekend'],
                ['Gavin Richard’s pro record',
                 'https://fightannex.com/fighters/gavin-richard'],
            ],
        },
    },
    'boxing-930105': {
        'alexander-father-son-zanesville-the-awakening': {
            'published_at': '2026-12-09T21:37:43+00:00',
            'published_on': '2026-12-09',
            'type': 'Card preview',
            'title': 'A Father and Son Share the Bill as Boxing Returns to Zanesville',
            'summary': (
                'Brandon and Keyshawn Alexander are scheduled for separate bouts at the '
                'Muskingum County Fairgrounds on Dec. 19.'
            ),
            'body': (
                'Brandon Alexander and Keyshawn Alexander are set to box on the same show '
                'when The Awakening comes to the Muskingum County Fairgrounds on Saturday, '
                'Dec. 19. WHIZ reports that the family booking accompanies Zanesville’s first '
                'boxing show in more than half a century.\n\n'
                'The Alexanders are father and son. Each is due to have his own bout on the '
                'Zanesville bill. That gives the show a local story beyond the return of '
                'boxing itself. The same audience gets to see two generations of one family '
                'take their turns in the ring in a city that has gone decades without a show '
                'like it.\n\n'
                'The event announcement lists professional and amateur bouts. For local '
                'clubs, the amateur portion puts newer boxers on the same card as experienced '
                'pros, with the fairgrounds giving the show a venue close to home.'
            ),
            'sources': [
                ['WHIZ reporting on the Alexanders and Zanesville’s return',
                 'https://www.whiznews.com/father-and-son-step-into-squared-circle-as-the-awakening-brings-boxing-back-to-zanesville/'],
                ['Pro-am event listing',
                 'https://stayhappening.com/e/the-awakening-boxing-event-E2IT002WJ8Q'],
            ],
        },
    },
    'pa-247-mma-at-the-venue-9': {
        'goss-cantolina-155-return-pittsburgh': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'The Goss–Cantolina Trilogy Moves to 155 Pounds',
            'summary': (
                'The Pittsburgh-area rivals will meet as professionals at Sunny Days Arena.'
            ),
            'body': (
                'Ethan Goss and Richie Cantolina have already shared two sets of scorecards. Both went '
                'Cantolina’s way when they were amateurs. At 247 MMA at the Venue 9, the matchup is being '
                'advertised at 155 pounds and under professional rules.\n\n'
                'That gives the Jan. 30 fight in North Versailles a different context from either of the '
                'first two meetings. Years of separate careers stand between those scorecards and these '
                'walkouts. Cantolina gets to see how familiar Goss still feels under a different ruleset. '
                'Goss gets a chance to change the most persistent line in their shared history, one '
                'neither man has been able to rewrite since the amateur days.'
            ),
        },
        'goss-cantolina-trilogy-north-versailles': {
            'published_at': '2026-12-09T21:37:43+00:00',
            'published_on': '2026-12-09',
            'type': 'Card preview',
            'title': 'Ethan Goss and Richie Cantolina Take Their Rivalry Into the Pro Ranks',
            'summary': (
                'Cantolina won both amateur meetings. Their first pro fight headlines the '
                'Jan. 30 North Versailles card.'
            ),
            'body': (
                'Richie Cantolina and Ethan Goss fought twice as amateurs, and Cantolina won '
                'both bouts on the judges’ cards. More than a decade later, they’re scheduled '
                'to fight as professionals for the first time when they headline 247 MMA at '
                'the Venue 9 on Saturday, Jan. 30, at Sunny Days Arena in North Versailles.\n\n'
                'Goss fights out of Petersburg, Pennsylvania, and has since competed for the '
                'PFL. The two amateur losses still give the January fight a particular '
                'history. One was a split decision at Pinnacle FC in November 2013. Another '
                'was a split decision at CDMMA. Fans who saw only Goss’s professional run '
                'will get a look at a rivalry that began before either man was fighting for a '
                'paycheck.\n\n'
                'The listing gives the show a 7 p.m. Eastern start. Cantolina comes in with '
                'two close decisions over Goss. The third meeting will be entered on their '
                'professional records.'
            ),
            'sources': [
                ['247 Fighting Championships event listing',
                 'https://www.tixr.com/groups/247fighting/events/247-mma-at-the-venue-9-214677'],
                ['Promoter’s description of the trilogy',
                 'https://www.townplanner.com/event/899148/'],
                ['Goss’s amateur and pro record',
                 'https://fullfightcard.com/fighter/ethan-goss'],
                ['PFL fighter profile',
                 'https://pflmma.com/index.php/wt-fighter/ethan-goss'],
            ],
        },
    },
    'pa-art-of-war-50': {
        'art-of-war-50-from-2300-arena-to-valley-forge': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Feature',
            'title': 'Art of War Reached 50 at a Venue It Keeps Coming Back To',
            'summary': (
                'The Dec. 12 card was another stop in a regular rotation between Philadelphia and King of '
                'Prussia.'
            ),
            'body': (
                'Art of War Cage Fighting staged No. 50 at Valley Forge Casino Resort on Dec. 12. The '
                'promotion’s first show was in East Petersburg in 2017, and it spent much of its early '
                'run at 2300 Arena in South Philadelphia. By the time it reached 50, King of Prussia had '
                'become one of the places fans could expect to see it again.\n\n'
                'Valley Forge had already hosted Nos. 45, 46 and 48. The 50th card was booked with Mikeal '
                'Kennedy against Travis Foster and Philadelphia-area names elsewhere on the bill, '
                'including Chauncey Simmons Jr. The milestone puts a number on what has become routine '
                'for local fans: another Art of War card within a drive of the city where the promotion '
                'spent its early years.'
            ),
        },
        'kennedy-foster-art-of-war-50-middleweight-title': {
            'published_at': '2026-12-09T21:37:43+00:00',
            'published_on': '2026-12-09',
            'type': 'Card preview',
            'title': 'Mikeal Kennedy and Travis Foster Meet for the Middleweight Belt at Art of War 50',
            'summary': (
                'Kennedy returns to Valley Forge Casino Resort to meet Foster for the vacant '
                'middleweight title.'
            ),
            'body': (
                'Mikeal Kennedy returns to Valley Forge Casino Resort on Saturday, Dec. 12, '
                'to meet Travis Foster for the vacant middleweight title at Art of War Cage '
                'Fighting 50. The commission registry lists the event in King of Prussia, and '
                'the promotion has advertised the matchup.\n\n'
                'Kennedy won a title bout on the Art of War 48 card at the same venue in '
                "June. Foster's pro record includes a previous appearance for Art of War "
                'against Ian Allston. His career began in 2016, giving Kennedy a veteran '
                'opponent for the promotion’s 50th numbered show.\n\n'
                'Kennedy has already won a championship bout in this building. Foster has '
                'experience on Art of War cards and years of professional competition '
                'elsewhere. Their paths intersect in a fight that will give the promotion a '
                'new middleweight titleholder.'
            ),
            'sources': [
                ['Promoter’s matchup announcement',
                 'https://imginn.com/p/DgG_XtXhYtC/'],
                ['Combat Registry event details',
                 'https://www.combatreg.com/events/ART-OF-WAR-50:b6e50a5a-c011-4c87-af3e-03737b1bc3e0'],
                ['Art of War 48 results',
                 'https://www.sherdog.com/events/AOW-48-Art-of-War-Cage-Fighting-48-112299'],
                ['Foster’s record',
                 'https://www.sherdog.com/fighter/Travis-Foster-132609'],
            ],
        },
    },
    'pa-south-philly-showdown-3': {
        'blumenfeld-tenth-knockout-south-philly-showdown': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Event recap',
            'title': 'Thomas Blumenfeld Got Knockout No. 10 in South Philly',
            'summary': (
                'The unbeaten lightweight stopped Oscar Barajas in the third at 2300 Arena.'
            ),
            'body': (
                'Shinard Bunch upset Gabriel Maestre at the top of the Dec. 11 South Philly Showdown. '
                'Earlier at 2300 Arena, Thomas Blumenfeld brought his own night to a stop in the third '
                'round. He beat Oscar Barajas to move to 14–0 with 10 knockouts.\n\n'
                'The lightweight fight was scheduled for six rounds, and Blumenfeld finished it before '
                'the second half. It was his third appearance of the year. Dennis Thompson was even '
                'quicker on the same bill, with a stoppage at 54 seconds. South Philly got a main event '
                'that needed the judges and an undercard where two fighters took the cards out of play '
                'early.'
            ),
        },
        'maestre-bunch-south-philly-showdown-3': {
            'published_at': '2026-12-09T21:37:43+00:00',
            'published_on': '2026-12-09',
            'type': 'Card preview',
            'title': 'Gabriel Maestre and Shinard Bunch Top South Philly Showdown Round 3',
            'summary': (
                'Former interim champion Maestre meets Trenton’s Bunch over eight rounds on '
                'Dec. 11.'
            ),
            'body': (
                'Former WBA interim champion Gabriel Maestre meets Shinard Bunch in an '
                'eight-round welterweight bout at 2300 Arena on Friday, Dec. 11. The fight '
                'headlines Rising Star Promotions’ third South Philly Showdown, following two '
                'earlier shows in the city this year.\n\n'
                'Maestre, from Barcelona, Venezuela, brings a 7–1–1 record with six '
                'knockouts. Bunch, from Trenton, New Jersey, is listed at 22–4–1 with 18 '
                'knockouts. Maestre has the higher title credential, while Bunch has three '
                'times as many recorded professional fights. Philadelphia fans get to see '
                'them over a scheduled eight rounds.\n\n'
                'The card also features Thomas Blumenfeld, who is listed opposite Oscar '
                'Barajas, and Kahshad Elliott, who is listed against Demarcus Layton. The '
                'promoter lists 7 p.m. Eastern for the show at 2300 Arena.'
            ),
            'sources': [
                ['Rising Star’s official matchup announcement',
                 'https://www.rspboxing.com/'],
                ['Maestre–Bunch records and bout listing',
                 'https://fightannex.com/fights/2026-12-11-gabriel-maestre-vs-shinard-bunch'],
                ['Undercard pairings',
                 'https://fightannex.com/en/fights/later/2026-12'],
            ],
        },
    },
    'pa-brown-ramirez-payan-2027-01-09': {
        'two-more-matchups-philadelphia-2300-arena-january': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Pagan and Villa Campuzano Give the 2300 Arena Undercard a Matchup to Watch',
            'summary': (
                'The Jan. 9 Philadelphia card has named pairings below Brown versus Ramirez Payan.'
            ),
            'body': (
                'Rasheen Brown against Andy Ramirez Payan is the eight-round headliner to plan around on '
                'Jan. 9. The Philadelphia show has a couple of undercard pairings worth keeping in view, '
                'too. Anthony Pagan is listed against Carlos Villa Campuzano at super lightweight, while '
                'Steven Williams is matched with Julio Dos Santos at heavyweight.\n\n'
                'Several other boxers on the announced bill are still waiting for opponents to be listed. '
                'Pagan and Villa Campuzano already have one another. They’re the pair to circle if you '
                'usually wait until the main event before looking at who’s fighting at 2300 Arena.'
            ),
        },
        'brown-ramirez-payan-philadelphia-2300-arena': {
            'published_at': '2026-12-09T21:37:43+00:00',
            'published_on': '2026-12-09',
            'type': 'Card preview',
            'title': 'Rasheen Brown Meets Unbeaten Andy Ramirez Payan at 2300 Arena',
            'summary': (
                'Brown meets an unbeaten opponent in the reported Jan. 9 super-featherweight '
                'headliner.'
            ),
            'body': (
                'Rasheen Brown is listed to face Andy Ramirez Payan at Philadelphia’s 2300 '
                'Arena on Saturday, Jan. 9. The super-featherweight matchup gives the city '
                'another boxing headliner less than a month after the venue hosts South '
                'Philly Showdown.\n\n'
                'Brown enters with 16 wins in 17 recorded bouts, ten of them by knockout. '
                'Ramirez Payan is listed at 11–0 with nine knockouts. Brown has six more '
                'recorded bouts, while Ramirez Payan has stopped nine of the eleven men he '
                'has beaten. Each has ended more than half of his wins inside the distance.\n\n'
                'The pairing is listed at 130 pounds, with Blue Corner Promotions and King’s '
                'Promotions associated with the event. It gives Ramirez Payan a chance to '
                'carry his unbeaten record through a headliner in Philadelphia against a '
                'fighter with more professional rounds behind him.'
            ),
            'sources': [
                ['Brown–Ramirez Payan fight listing and records',
                 'https://fightannex.com/en/fights/2027-01-09-rasheen-brown-vs-andy-ramirez-payan'],
                ['Promoter and weight listing',
                 'https://betnomicsmma.com/boxing/promotions/'],
            ],
        },
    },
    'az-pbc-benavidez-cieslak-2026-12-05': {
        'benavidez-cieslak-three-cruiserweight-titles-glendale': {
            'published_at': '2026-12-09T21:32:58+00:00',
            'published_on': '2026-12-09',
            'type': 'Report',
            'title': 'David Benavidez Unifies Three Cruiserweight Titles in Glendale',
            'summary': (
                'Benavidez stopped Michał Cieślak in the third round to add the WBC belt to '
                'his WBA and WBO titles.'
            ),
            'body': (
                'David Benavidez stopped Michał Cieślak at 2:19 of the third round on Dec. 5 '
                'at Desert Diamond Arena. The Phoenix native added Cieślak’s WBC '
                'cruiserweight title to the WBA and WBO belts he already held and improved to '
                '33–0 with 27 knockouts.\n\n'
                'Cieślak took the fight to Benavidez early. By the third, Benavidez had '
                'dropped him twice. The referee stepped in after Benavidez trapped Cieślak in '
                'a corner and landed another series of punches. The Glendale win was '
                'Benavidez’s second at cruiserweight after his sixth-round knockout of '
                'Gilberto “Zurdo” Ramírez in May, the fight that brought him his first two '
                'belts at 200 pounds.\n\n'
                'In the co-main event, Vergil Ortiz Jr. earned a ten-round majority decision '
                'over Brian Mendoza in his middleweight debut. Mendoza took the fight after '
                'Keith Thurman was injured. Two judges scored it 98–92 for Ortiz, and the '
                'third had it 95–95.'
            ),
            'sources': [
                ['Premier Boxing Champions’ Glendale results',
                 'https://www.premierboxingchampions.com/events/391735'],
                ['Associated Press report from Glendale',
                 'https://abcnews.com/Sports/wireStory/benavidez-stays-undefeated-earns-wbc-cruiserweight-title-after-138699153'],
                ['Ramírez–Benavidez result',
                 'https://presscenter.premierboxingchampions.com/press-releases/341066'],
            ],
        },
        'elijah-garcia-thomas-otoole-glendale': {
            'published_at': '2026-12-09T21:32:58+00:00',
            'published_on': '2026-12-09',
            'type': 'Report',
            'title': 'Phoenix’s Elijah Garcia Hands Thomas O’Toole His First Defeat',
            'summary': (
                'The Phoenix southpaw stopped previously unbeaten Thomas O’Toole in the fifth '
                'round at Desert Diamond Arena.'
            ),
            'body': (
                'Elijah Garcia gave the home crowd a stoppage of its own before David '
                'Benavidez took the ring in Glendale on Dec. 5. The Phoenix southpaw stopped '
                'previously unbeaten Thomas O’Toole at 2:15 of the fifth round in a scheduled '
                'ten-round super-middleweight bout.\n\n'
                'The finish followed several rounds of work to the body. CompuBox credited '
                'Garcia with 47 landed body punches and recorded the shot that dropped '
                'O’Toole in the fifth as a body punch. For O’Toole, it was the first loss of '
                'his professional career. For Garcia, it was a win in front of the same '
                'Arizona boxing community that saw him make his U.S. pro debut in Phoenix in '
                '2021.\n\n'
                'Garcia’s earlier step up in opposition included two close fights at '
                'middleweight, a split-decision loss to Kyrone Davis and a split-decision win '
                'over Terrell Gausha. Against O’Toole at super middleweight, Garcia ended the '
                'bout before it reached the judges.'
            ),
            'sources': [
                ['Premier Boxing Champions’ official result',
                 'https://www.premierboxingchampions.com/events/391735'],
                ['CompuBox round data',
                 'https://app2.compuboxdata.com/round-stats/17068#page=1'],
                ['Garcia’s fighter profile',
                 'https://www.premierboxingchampions.com/fighters/309006'],
                ['Garcia’s bout history',
                 'https://fightannex.com/en/fighters/elijah-garcia'],
            ],
        },
    },
    'boxing-931820': {
        'rise-of-the-warriors-south-phoenix-boxing-guide': {
            'published_at': '2026-12-09T21:32:58+00:00',
            'published_on': '2026-12-09',
            'type': 'Event guide',
            'title': 'South Phoenix Boxing Sets Rise of the Warriors for Feb. 13',
            'summary': (
                'The Feb. 13 amateur show is scheduled for NFL YET College Prep Academy in '
                'Phoenix. Pairings are pending.'
            ),
            'body': (
                'South Phoenix Boxing will host Rise of the Warriors on Saturday, Feb. 13, '
                '2027, at NFL YET College Prep Academy. USA Boxing lists the amateur event at '
                '222 E. Olympic Drive in Phoenix under sanction 27-48-931820.\n\n'
                'The public schedule gives a 7 a.m. to 9 p.m. local event window. Individual '
                'bout times and pairings are pending. Spectators looking for a particular '
                'boxer or club will need the bout sheet for the session and ring order.\n\n'
                'The February event follows a slate of late-2026 amateur shows that included '
                'Fright Night Fights in Phoenix and the Gene Lewis Invitational in Mesa. Rise '
                'of the Warriors adds another date for fans who follow club boxing in the '
                'Valley.'
            ),
            'sources': [
                ['USA Boxing’s Rise of the Warriors listing',
                 'https://usab.webpoint.us/wp15/Events2/ViewEvt-wp.php?EventID=931820'],
                ['Old School Boxing’s Arizona amateur event archive',
                 'https://www.oldschoolbc.com/events/'],
            ],
        },
    },
    'fl-bkfc-97-hollywood': {
        'bryce-henry-stops-clay-collard-bkfc-97-results': {
            'published_at': '2026-12-12T19:21:50+00:00',
            'published_on': '2026-12-12',
            'type': 'Event recap',
            'title': 'Bryce Henry Stops Clay Collard for His Ninth Straight Finish at BKFC 97',
            'summary': (
                'Collard stayed on his stool after three rounds. Gorjan Slaveski rallied to stop Joe'
                ' Elmore, and Jessica Eye edged Sofia Landi in Hollywood.'
            ),
            'body': (
                'Bryce Henry moved to 9–0 on Friday at Hard Rock Live in Hollywood, Florida, when Clay'
                ' Collard stayed on his stool after the third round. BKFC recorded the welterweight main'
                ' event as a TKO at 2:00 of Round 3. All nine of Henry’s wins have come by stoppage.'
                '\n\nGorjan Slaveski had to get off the canvas to win the co-main event. The former'
                ' welterweight champion dropped Joe Elmore four times after being knocked down himself and'
                ' ended the fight 59 seconds into the second round. It was his third straight win.'
                '\n\nJessica Eye got a split decision over Sofia Landi to go 2–0 in BKFC. One judge gave Eye'
                ' all five rounds. The other two each scored it 48–47, one for Eye and one for Landi.'
                '\n\nHoward Davis and Elvin Brito fought to a majority draw. One judge had Davis ahead, but'
                ' the other two turned in 47–47 cards. Brito lost a point in the fourth round for repeated'
                ' blows to the back of the head.'
            ),
            'reader_links': [
                ['Official BKFC 97 results',
                 'https://www.bkfc.com/news/bkfc-97-results'],
            ],
        },
        'opinion-bryce-henry-title-path-bkfc-97': {
            'published_at': '2026-12-10T17:00:00+00:00',
            'published_on': '2026-12-10',
            'type': 'Opinion',
            'title': 'If Bryce Henry Beats Clay Collard, BKFC Should Spell Out His Title Path',
            'summary': 'BKFC ranks Henry No. 1 at welterweight. If he wins Friday, the promotion should tell him what stands between him and a title fight.',
            'body': (
                'If Bryce Henry beats Clay Collard at BKFC 97 on Friday, the promotion should be able to answer one question before announcing Henry’s next opponent. Where does its No. 1 welterweight fit into the title picture?\n'
                '\n'
                'Henry enters the Hollywood main event at 8–0. He finished Carlos Trinidad-Snake in August, and BKFC now ranks Trinidad-Snake directly behind him. Collard presents a different test. He has years of professional boxing and MMA experience, including a PFL championship-final run, but only one BKFC bout so far. A win over Collard would add to Henry’s case. The case already rests on what Henry has done in this division.\n'
                '\n'
                'BKFC’s rankings also show why the answer may take more than a date and an opponent. Dustin Pague is listed as welterweight champion and Rico Franco as interim champion. If BKFC intends to settle the two belts first, say so and tell fans whether Henry gets the winner. If Henry needs another eliminator, explain what that bout would decide before he takes it.\n'
                '\n'
                'The promotion can keep the calendar flexible while being clear about the order. With a win Friday, Henry would have earned a public answer about who is ahead of him and what he has to do next. That would give his next fight stakes fans can understand before the opening bell.'
            ),
            'sources': [
                ['BKFC welterweight rankings', 'https://www.bkfc.com/rankings'],
                ['BKFC 97 official card', 'https://www.bkfc.com/events/bkfc-hollywood-3'],
                ['Bryce Henry’s BKFC profile', 'https://www.bkfc.com/fighters/bryce-henry'],
                ['Clay Collard’s BKFC profile', 'https://www.bkfc.com/fighters/clay-collard'],
            ],
        },
        'opinion-broadcast-lineup-bkfc-97': {
            'published_at': '2026-12-10T17:00:00+00:00',
            'published_on': '2026-12-10',
            'type': 'Opinion',
            'title': 'Fight Fans Shouldn’t Have to Cross-Check the Card They’re Paying to Watch',
            'summary': 'BKFC and TrillerTV listed different opponents for Jessica Eye. A dated card update on the purchase page would give viewers a reliable place to check.',
            'body': (
                'On Wednesday, fans looking up Jessica Eye’s featured bout at BKFC 97 could find two different answers. BKFC’s event page listed Sofia Landi. TrillerTV’s event page still listed Desiree Yanez. The two pages still listed different opponents on Thursday morning. If Eye’s bout was your reason for buying the broadcast, the page where you could buy it gave you the older matchup.\n'
                '\n'
                'Cards change late in fight week. Fans can live with that. They should be able to see who is scheduled to fight from the same page where they buy the broadcast. A generic “card subject to change” warning tells them a replacement is possible. A dated update tells them one has actually happened.\n'
                '\n'
                'BKFC and its broadcast partners could fix this with a single promoter-maintained card that partners can display or link prominently beside the purchase button. When a featured bout changes, the notice can name the outgoing and incoming fighters, give the time of the update, and say whether the replacement is official or still pending. That gives viewers one place to check again on Friday.\n'
                '\n'
                'The same information would help the fighters. Landi is listed for a featured bout against a former UFC title challenger. Her name belongs wherever viewers are deciding whether to watch it.'
            ),
            'sources': [
                ['BKFC 97 official lineup', 'https://www.bkfc.com/events/bkfc-hollywood-3'],
                ['BKFC’s fight-week broadcast listing', 'https://www.youtube.com/watch?v=vdqL-OeEh5w'],
                ['TrillerTV purchase and event page', 'https://www.trillertv.com/watch/bkfc-97-henry-vs-collard/2pldl/'],
                ['Hotdog Fighting’s report on the opponent change', 'https://hotdogfighting.com/regional/events/fl-bkfc-97-hollywood/stories/jessica-eye-sofia-landi-bkfc-97'],
            ],
        },
        'howard-davis-elvin-brito-bkfc-97': {
            'published_on': '2026-12-09',
            'type': 'Card preview',
            'title': 'Howard Davis Returns to Hollywood Against BKFC Pioneer Elvin Brito',
            'summary': (
                'Davis returns after a year away to face BKFC’s first welterweight champion. '
                'Both lost their most recent bouts to the same fighter.'
            ),
            'body': (
                'Howard Davis last fought at Hard Rock Live in December 2025. He returns to the '
                'Hollywood venue on Dec. 11 to box Elvin Brito on the BKFC 97 main card. BKFC '
                'lists the bout at lightweight, a division Davis has fought in alongside featherweight.\n\n'
                '## The common opponent\n\n'
                'Florida Athletic Commission records show Ramiro Figueroa beat Davis in Hollywood '
                'on Dec. 5, 2025. Figueroa then beat Brito by unanimous decision at BKFC 88 in Denver '
                'on April 17. That gives Friday’s matchup a shared point of reference. The two '
                'fights took place four months apart, and Davis has been out of competition longer.\n\n'
                '## Brito’s early place in BKFC history\n\n'
                'Brito first boxed for the promotion at BKFC 3. He later beat Kaleb Harris by '
                'split decision to become its first welterweight champion. Davis joined at '
                'BKFC 22 and has since faced former champions including Kai Stewart and Luis '
                'Palomino. Friday pairs two fighters who have spent years on the same circuit '
                'but took different routes to the lightweight division.\n\n'
                'Davis and Brito are on the main card at Hard Rock Live. BKFC lists an 8 p.m. '
                'Eastern start for that portion of the Dec. 11 broadcast.'
            ),
            'sources': [
                ['Official BKFC 97 card', 'https://www.bkfc.com/events/bkfc-hollywood-3'],
                ['Howard Davis’s BKFC profile', 'https://www.bkfc.com/fighters/howard-davis'],
                ['Elvin Brito’s BKFC profile', 'https://www.bkfc.com/fighters/elvin-brito'],
                ['Florida Athletic Commission’s December 2025 results',
                 'https://www2.myfloridalicense.com/pro/sbc/documents/12-05-2025-BKFC_Promotions-Results_without_med.pdf'],
                ['BKFC 88 Denver results', 'https://www.bkfc.com/events/bkfc-denver'],
                ['Sports Illustrated’s BKFC 88 results',
                 'https://www.si.com/fannation/boxing/bkfc-88-live-results-chris-camozzi-vs-esteban-rodriguez'],
            ],
        },
        'francesco-ricchi-zeb-vincent-bkfc-97': {
            'published_on': '2026-12-09',
            'type': 'Card preview',
            'title': 'Francesco Ricchi Returns to Hollywood to Face Zeb Vincent at BKFC 97',
            'summary': (
                'The former interim middleweight champion faces Vincent at the venue where he '
                'beat Dallas Davison last year.'
            ),
            'body': (
                'Francesco Ricchi returns to Hard Rock Live on Friday for a middleweight bout '
                'against Zeb Vincent. BKFC lists Ricchi at 7–3 and Vincent at 3–5. Both are '
                'coming off stoppage losses, and each will be looking for his first BKFC win '
                'of 2026.\n\n'
                'Ricchi earned the interim middleweight title against Uly Diaz in June 2022 '
                'and went on to face David Mundell for the undisputed title. Friday brings '
                'him back to the Hollywood venue where he stopped Dallas Davison in the '
                'second round in July 2025. His most recent bout took him to Rome, where '
                'Josef Hála stopped him in the third round that October.\n\n'
                'Vincent competed more recently, sharing the August Sturgis card with '
                'Friday’s headliner Clay Collard. Vincent lost to Alonzo Martinez in the '
                'second round. Collard faced Daniel Keepers on that same show, which gives '
                'Friday’s Hollywood card two returning names from the Sturgis lineup.\n\n'
                'BKFC lists Ricchi–Vincent on the Dec. 11 main card, scheduled to start at '
                '8 p.m. Eastern.'
            ),
            'sources': [
                ['Official BKFC 97 card', 'https://www.bkfc.com/events/bkfc-hollywood-3'],
                ['Ricchi’s BKFC profile and title history', 'https://www.bkfc.com/fighters/francesco-ricchi'],
                ['Florida Athletic Commission’s July 2025 results',
                 'https://www2.myfloridalicense.com/pro/sbc/documents/07-12-2025-BKFC_Promotions-Results_without_med.pdf'],
                ['BKFC 83 Rome results', 'https://bareknuckleheroes.com/bkfc-83-rome-camozzi-vs-sakara-results/'],
                ['Vincent’s BKFC profile', 'https://www.bkfc.com/fighters/zeb-vincent'],
                ['BKFC Sturgis card', 'https://www.bkfc.com/events/bkfc-fight-night-sturgis'],
                ['Vincent’s recent results', 'https://bareandbrawl.com/network/bareknuckle/fighters/zeb-vincent/'],
            ],
        },
        'bkfc-97-free-prelims-watch-guide': {
            'published_on': '2026-12-09',
            'type': 'Card preview',
            'title': 'BKFC 97 Free Prelims and How to Watch Friday’s Hollywood Card',
            'summary': (
                'Two featherweight bouts and one welterweight bout are listed for the 7 p.m. '
                'Eastern prelim broadcast. The main card follows at 8 p.m.'
            ),
            'body': (
                'BKFC 97 starts Friday, Dec. 11, with three free prelims at Hard Rock Live in '
                'Hollywood, Florida. The promotion lists the prelims for 7 p.m. Eastern '
                '(4 p.m. Pacific) and the main card for 8 p.m. Eastern (5 p.m. Pacific).\n\n'
                '## Who’s on the free prelims\n\n'
                'Billy Gonzalez is scheduled to make his BKFC debut against Angelo Colon. '
                'The other featherweight bout pairs Romain Courcier with Alex Castro. '
                'At welterweight, Rudoleh Cameron meets Jason DiNunzio. DiNunzio went '
                'five rounds with Quintan Foye at lightweight in Clearwater in April, '
                'losing by unanimous decision.\n\n'
                '## Where to watch\n\n'
                'BKFC lists the free fights on its app and has a YouTube countdown and '
                'free-fights stream. The official event page carries the promotion’s main-card '
                'viewing link, and TrillerTV also lists an 8 p.m. Eastern broadcast. The '
                'Henry–Collard main event comes later in that broadcast. Pairings and bout '
                'order can change before fight night.'
            ),
            'sources': [
                ['BKFC 97 official card and viewing links', 'https://www.bkfc.com/events/bkfc-hollywood-3'],
                ['BKFC’s free prelim stream', 'https://www.youtube.com/watch?v=vdqL-OeEh5w'],
                ['TrillerTV’s main-card broadcast listing',
                 'https://www.trillertv.com/watch/bkfc-97-henry-vs-collard/2pldl/'],
                ['Prelim reporting from Bare Knuckle Heroes', 'https://bareknuckleheroes.com/bkfc-97-fight-card-how-to-watch/'],
                ['FIGHTMAG’s Clearwater results', 'https://www.fightmag.com/bkfc-clearwater-gaskins-vs-guymon-results/'],
            ],
        },
        'jessica-eye-sofia-landi-bkfc-97': {
            'published_on': '2026-12-09',
            'type': 'Report',
            'title': 'Sofia Landi Replaces Desiree Yanez Against Jessica Eye at BKFC 97',
            'summary': (
                'BKFC now lists Landi in Friday’s featured flyweight bout at Hard Rock Live. '
                'Both fighters have made one previous BKFC appearance.'
            ),
            'body': (
                'Jessica Eye has a new opponent for Friday in Hollywood, Florida. BKFC’s Dec. 11 '
                'event page lists the former UFC flyweight title challenger against Argentina’s '
                'Sofia Landi. The earlier TrillerTV listing named Desiree Yanez, who also still '
                'appears opposite Eye on Yanez’s BKFC fighter page. The promoter’s current event '
                'page and its fight-week broadcast listing both name Landi.\n\n'
                '## Two very different BKFC debuts\n\n'
                'Eye boxed all five rounds against Mariya Agapova at BKFC 76 in June 2025. '
                'The judges awarded Eye a unanimous decision that night, but the Texas '
                'Department of Licensing and Regulation later changed the result to a no contest, '
                'as reported by MMA Fighting. In the UFC, Eye challenged Valentina Shevchenko '
                'for the flyweight title in 2019.\n\n'
                'Landi made her BKFC debut against Christine Ferea at Fenway Park in August. '
                'Ferea won by knockout 33 seconds into the second round. BKFC’s profile for Landi '
                'credits the Argentine with three knockout or technical knockout wins and two '
                'submission wins in professional MMA. She goes from facing an established BKFC '
                'champion in her debut to facing a former UFC title challenger in her second bout.\n\n'
                'The flyweight bout is on the main card, which BKFC lists for 8 p.m. Eastern. '
                'The free prelims are scheduled for 7 p.m. Eastern.'
            ),
            'sources': [
                ['BKFC 97 official fight card', 'https://www.bkfc.com/events/bkfc-hollywood-3'],
                ['BKFC fight-week broadcast listing', 'https://www.youtube.com/watch?v=vdqL-OeEh5w'],
                ['Earlier TrillerTV lineup', 'https://www.trillertv.com/watch/bkfc-97-henry-vs-collard/2pldl/'],
                ['Jessica Eye’s UFC record', 'https://www.ufc.com/athlete/jessica-eye'],
                ['MMA Fighting report on the Texas ruling',
                 'https://www.mmafighting.com/bkfc/460949/jessica-eye-sees-first-win-since-2019-overturned-due-to-failed-drug-test'],
                ['Landi’s BKFC profile', 'https://www.bkfc.com/fighters/sophia-landi'],
                ['BKFC 92 results', 'https://www.bkfc.com/events/bkfc-92'],
            ],
        },
        'gorjan-slaveski-joe-elmore-bkfc-97': {
            'published_on': '2026-12-09',
            'type': 'Card preview',
            'title': 'Former Champion Gorjan Slaveski Meets Joe Elmore in the BKFC 97 Co-Main',
            'summary': (
                'Slaveski returns to the Hollywood venue where he beat Jonny Tello in June. '
                'Elmore moves back to welterweight after going five rounds with Mike Richman at middleweight.'
            ),
            'body': (
                'Gorjan Slaveski and Joe Elmore meet in Friday’s welterweight co-main event at '
                'Hard Rock Live. Slaveski enters at 8–1 in BKFC, while Elmore is 2–5. Both fought '
                'five full rounds in their most recent appearances, but they did so in different '
                'divisions and left with different results.\n\n'
                '## Slaveski’s last Hollywood appearance\n\n'
                'Slaveski won the BKFC welterweight title against Jake Lindsey in Miami in 2023. '
                'In June, he dropped Jonny Tello and won a unanimous decision at Hard Rock Live. '
                'That was the same card on which Bryce Henry beat Julian Lane by disqualification. '
                'Both Slaveski and Henry return to the venue Friday in separate welterweight bouts.\n\n'
                '## Elmore returns to welterweight\n\n'
                'Elmore’s last bout was at 175 pounds against Mike Richman at KnuckleMania VI in '
                'Philadelphia in February. Richman won by majority decision, meaning one judge '
                'scored it a draw. BKFC lists Friday’s bout at welterweight. Elmore came to bare-knuckle '
                'boxing after a 25-fight professional MMA career that included Bellator and LFA.\n\n'
                'BKFC has billed Slaveski–Elmore as a welterweight co-main event. The main card '
                'starts at 8 p.m. Eastern, with Henry and Clay Collard scheduled to headline.'
            ),
            'sources': [
                ['BKFC 97 official fight card', 'https://www.bkfc.com/events/bkfc-hollywood-3'],
                ['BKFC 49 official Slaveski–Lindsey results',
                 'https://watch.bkfc.com/bouts/594/bkfc-49-miami-slaveski-vs-lindsey'],
                ['Florida Athletic Commission’s June 4 Hollywood results',
                 'https://www2.myfloridalicense.com/pro/sbc/documents/06-04-2026-BKFC-Promotions-Results_without_med.pdf'],
                ['FIGHTMAG’s June Hollywood report and knockdown photo',
                 'https://www.fightmag.com/bkfc-hollywood-henry-vs-lane-live-results/'],
                ['BKFC KnuckleMania VI results', 'https://www.bkfc.com/events/knucklemania-vi'],
                ['Elmore’s BKFC profile', 'https://www.bkfc.com/fighters/joe-elmore'],
            ],
        },
        'henry-collard-bkfc-97-hollywood': {
            'published_at': '2026-12-08T23:59:21+00:00',
            'published_on': '2026-12-08',
            'type': 'Card preview',
            'title': 'Unbeaten Bryce Henry Faces Clay Collard at BKFC 97 in Hollywood',
            'summary': (
                'Henry is 8–0 in bare-knuckle boxing. Collard brings years of pro boxing and '
                'MMA experience to the Dec. 11 main event.'
            ),
            'body': (
                'Bryce Henry knocked out Carlos Trinidad-Snake in the second round at Mohegan '
                'Sun in August, taking his bare-knuckle record to 8–0. BKFC lists Henry as its '
                'No. 1 welterweight contender. He puts that unbeaten record on the line '
                'against Clay Collard on Friday, Dec. 11, at Hard Rock Live in Hollywood, '
                'Florida.\n\n'
                'Collard has fought in the UFC and the PFL and put together a professional '
                'boxing career alongside his MMA bouts. His PFL wins include decisions over '
                'Anthony Pettis and Shane Burgos. His first BKFC appearance came in August '
                'against Daniel Keepers, whom he stopped in the third round. Henry has had '
                'seven more bare-knuckle bouts, while Collard brings experience from years '
                'across all three formats.\n\n'
                'The welterweight matchup headlines BKFC 97. The promotion lists the opening '
                'bouts at 7 p.m. Eastern and the main card at 8 p.m.'
            ),
            'sources': [
                ['BKFC 97 official fight card',
                 'https://www.bkfc.com/events/bkfc-hollywood-3'],
                ['Official BKFC rankings',
                 'https://www.bkfc.com/rankings'],
                ['BKFC fight history for Collard',
                 'https://www.bkfc.com/fighters/clay-collard'],
                ['August results for Henry and Collard',
                 'https://bareandbrawl.com/network/bareknuckle/events/bkfc-hollywood-3/'],
            ],
        },
    },
    'mo-carriage-club-2026-12-09': {
        'moore-thrall-kansas-city-carriage-club': {
            'published_at': '2026-12-08T23:24:05+00:00',
            'published_on': '2026-12-08',
            'type': 'Card preview',
            'title': 'Andre Moore Puts His Unbeaten Record on the Line Against Jacob Thrall',
            'summary': (
                'Moore is 6–0 and Thrall has stopped every opponent he has beaten in '
                'pro boxing. They meet Dec. 9 at the Carriage Club in Kansas City.'
            ),
            'body': (
                'Andre Moore won a close four-round decision over Nasser Matrane '
                'in Kansas City in April. He took another close one in September '
                'against Stephen Barbee, winning on two scorecards with the third '
                'even. His next scheduled bout is another four-rounder, this time '
                'against Jacob Thrall at the Carriage Club on Wednesday.\n\n'
                'FightAnnex lists the southpaw Moore at 6–0 and Thrall at 3–1–1 in '
                'pro boxing. Thrall has three stoppage wins, including a 15-second '
                'finish of Printice Canada in Topeka in May 2025. His last recorded '
                'boxing bout ended in a third-round loss to Dakoda Eighmy. With '
                'four rounds scheduled, a single close round could make the '
                'difference on the cards again for Moore.\n\n'
                'Published bout listings also pair Roger Carranco with Benito '
                'Mayorga and Josh Martin with Hayden Ferry. The Missouri Office '
                'of Athletics lists the Danger-Fire Promotions show for 7 p.m. Central.'
            ),
            'sources': [
                ['Missouri Office of Athletics calendar', 'https://pr.mo.gov/boards/athletics/Calendar.pdf#page=2'],
                ['FightAnnex matchup and fighter records',
                 'https://fightannex.com/en/fights/2026-12-09-jacob-thrall-vs-andre-moore'],
                ['Moore’s bout history', 'https://fightannex.com/en/fighters/andre-moore'],
                ['Thrall’s bout history', 'https://fightannex.com/en/fighters/jacob-thrall'],
                ['WISI Record Carriage Club bout listings', 'https://wisirec.com/events/carriage-club-2026-12-09'],
            ],
        },
    },
    'fl-boxlab-project-series-2026-12-10': {
        'quincey-williams-eight-round-sweep-project-series': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Event recap',
            'title': 'Quincey Williams Won Every Round in a Meeting of Unbeaten Boxers',
            'summary': (
                'Williams took three 80–72 scorecards against Eric Sanchez-Medina in Orlando.'
            ),
            'body': (
                'Quincey Williams and Eric Sanchez-Medina both came to Orlando unbeaten, each with six '
                'knockouts. Only one left with his record still clean. Williams won all eight rounds on '
                'all three cards on Dec. 10 at Caribe Royale, taking a unanimous decision and improving '
                'to 8–0.\n\n'
                'It was a different kind of result from the other big undercard wins. Angel Barrientes '
                'stopped Alex Vallecillo in the fifth, and Jeremy Adorno stopped Roberto Raul Rivera '
                'Gomez in the same round. Williams had to go every round with a fellow unbeaten boxer and '
                'didn’t give away one on any judge’s scorecard.'
            ),
        },
        'chaves-diaz-orlando-wbo-international-preview': {
            'published_at': '2026-12-08T23:24:05+00:00',
            'published_on': '2026-12-08',
            'type': 'Card preview',
            'title': 'Alan Chaves Meets Christopher Díaz for the WBO International Title in Orlando',
            'summary': (
                'Chaves returns from his first pro loss against a three-time world '
                'title challenger at Caribe Royale on Dec. 10.'
            ),
            'body': (
                'Alan Chaves won his first 22 pro fights, 19 by knockout. In '
                'September, Eridson Garcia took him ten rounds in Newark and won '
                'a unanimous decision. Chaves is back on Thursday against '
                'Christopher Díaz, with the WBO International lightweight title '
                'at stake on Matchroom and Boxlab’s Project Series card.\n\n'
                'Díaz brings 36 pro fights to the meeting. In September 2025, he '
                'went all 12 rounds with Eduardo Núñez in Los Mochis and lost on '
                'the cards in his third shot at a world title. This bout is at '
                '135 pounds, five pounds above the junior lightweight limit for '
                'that title fight. For Chaves, it is a chance to beat an opponent '
                'who has already spent twelve rounds with a reigning champion.\n\n'
                'On the same card, Dade City’s Roberto Gomez puts his 9–0 record '
                'up against Kissimmee’s Jeremy Adorno (11–1) in an eight-round '
                'junior lightweight bout. Matchroom lists the Orlando card live on DAZN.'
            ),
            'sources': [
                ['Matchroom Boxing event announcement',
                 'https://www.matchroomboxing.com/news/chaves-fights-diaz-in-latest-project-series-event-in-orlando/'],
                ['New Jersey commission result for Chaves vs. Garcia',
                 'https://www.nj.gov/oag/sacb/results/2026-0904_Official_Show_Results_Pro_Boxing-Prudential_Center_Newark_Matchroom.pdf#page=2'],
                ['BoxingScene results for Díaz vs. Núñez',
                 'https://www.boxingscene.com/events/eduardo-nunez-vs-christopher-diaz'],
            ],
        },
    },
    'ut-rival-series-vi': {
        'palafox-gallegos-two-ogden-debuts-rival-series': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Feature',
            'title': 'Two Debut Bookings Stood Out on Ogden’s Rival Series VI Card',
            'summary': (
                'Mark Palafox and Luis Gallegos were paired at super middleweight on the All Heart bill.'
            ),
            'body': (
                'Bobby Tabile drew most of the local attention going into Rival Series VI at Golden Spike '
                'Event Center. Mark Palafox and Luis Gallegos had a different billing on the Dec. 12 '
                'card. Both were listed for their professional debuts, and they were booked against each '
                'other at super middleweight.\n\n'
                'The lineup also advertised Josefina Soto against Rebekah Robinson with both boxers at '
                'the start of their pro records. Looking back at an Ogden card that had an unbeaten '
                'headliner to follow, those two pairings tell another part of the story. There were '
                'people on the same bill starting the record fans will look up the next time they’re '
                'announced.'
            ),
        },
        'tabile-huerta-rival-series-vi-ogden': {
            'published_at': '2026-12-08T23:24:05+00:00',
            'published_on': '2026-12-08',
            'type': 'Card preview',
            'title': 'Bobby Tabile Brings a 5–0 Record to Rival Series VI in Ogden',
            'summary': (
                'Tabile boxes Armando Huerta at 154 pounds on Dec. 12 at the Golden '
                'Spike Event Center.'
            ),
            'body': (
                'Bobby Tabile beat Eligio Hernandez Jr. twice on points in Ogden, '
                'most recently by majority decision in June. The 5–0 boxer faces '
                'Armando Huerta on Saturday at the same venue, where '
                'All Heart Promotions is bringing Rival Series VI to the Golden '
                'Spike Event Center. The bout is listed at 154 pounds.\n\n'
                'Huerta is 3–2 and has won twice by stoppage. One came in the first '
                'round against Najee Belcher in Salt Lake City. His most recent '
                'recorded bout ended in a unanimous decision loss to Dillan Nguyen '
                'in South Jordan in September. Tabile is trying to finish the year '
                'unbeaten against someone who has boxed on Utah cards since 2023 '
                'and already has a first-round finish in the state.\n\n'
                'Fight listings also pair Emmanuel Gonzalez with Orlando Ambriz '
                'on the Dec. 12 Ogden card.'
            ),
            'sources': [
                ['Rival Series VI event listing',
                 'https://app.fightbook.com/events/c24f18fe-b26b-476c-970a-9d0f87f2cb8c'],
                ['Fajador Rival Series VI card',
                 'https://fajador.com/rival-series-vi-devon-young-vs-john-castro-showdown/'],
                ['Utah fight reporting on Tabile',
                 'https://utahfightgame.blogspot.com/2026/12/'],
                ['FightAnnex bout history for Tabile', 'https://fightannex.com/en/fighters/bobby-tabile'],
                ['FightAnnex bout history for Huerta',
                 'https://fightannex.com/en/fighters/armando-huerta'],
            ],
        },
    },
    'nv-mma-f5ce6675e65e7cb0d571': {
        'xfc-55-fight-pass-debut-and-free-prelims': {
            'published_at': '2026-12-13T03:54:00+00:00',
            'published_on': '2026-12-12',
            'scheduled': True,
            'type': 'Opinion',
            'title': 'Opinion: The Free Prelims Are Worth Catching at XFC 55',
            'summary': (
                'The Las Vegas card marks XFC’s UFC Fight Pass debut. The first three bouts are scheduled'
                ' for the promotion’s YouTube channel.'
            ),
            'body': (
                'XFC’s first card on UFC Fight Pass starts with three bouts on YouTube. The promotion has'
                ' put the prelims for Dec. 17 at Sam’s Town Live on its own channel. If you’re there early'
                ' or watching from home, Anwar Naser’s debut is the one I’d circle.'
                '\n\nXFC lists Anwar Naser at 0–0 as a pro. That makes his welterweight bout with Sebastian'
                ' Mordecai the first chance to see how he handles a professional fight. Mordecai is 1–2,'
                ' so both men are still early enough in their careers that a single night can change what'
                ' their record looks like. I’d want to see how Naser responds if the bout goes into the'
                ' later rounds.'
                '\n\nThe announced prelims also pair Eric Beck with Gavin Rice at welterweight and Michael'
                ' Zahn with Viliami Kulu at heavyweight. The big draw remains the main event between'
                ' unbeaten Abe Alsaghir and Jacob Rosales. The free stream gives viewers a look at three'
                ' matchups before the broadcast switches over.'
            ),
            'reader_links': [
                ['XFC’s fight card and broadcast announcement',
                 'https://www.globenewswire.com/news-release/2026/12/02/3413888/0/en/xfc-55-features-killer-fight-card-big-finish-to-the-year.html'],
            ],
        },
        'annabel-kelly-kayla-stricker-xfc-55-profile': {
            'published_at': '2026-12-13T02:54:00+00:00',
            'published_on': '2026-12-12',
            'scheduled': True,
            'type': 'Feature',
            'title': 'Annabel Kelly Returns to Las Vegas After a July Submission Win',
            'summary': (
                'Kelly’s July win over Kendra McIntyre ended a two-fight skid. XFC has booked her against'
                ' Kayla Stricker on its Dec. 17 main card.'
            ),
            'body': (
                'Annabel Kelly went into July with two losses in a row. She left Tuff-N-Uff 155 with a'
                ' third-round submission of Kendra McIntyre and a 4–2 professional record. Her next'
                ' assignment is another Las Vegas fight. XFC has booked Kelly against Kayla Stricker at'
                ' 115 pounds on Dec. 17 at Sam’s Town Live.'
                '\n\nKelly made her pro debut with Fierce FC in 2023 and won her first three fights. A'
                ' submission loss to Karli Jo Patton and a stoppage loss to Sandra Jerez interrupted that'
                ' run. Against McIntyre, Kelly recorded the first submission win of her professional'
                ' career.'
                '\n\nStricker knows this promotion. She won her pro debut by split decision at XFC 50, then'
                ' picked up two stoppage wins at Island Fights. The run ended in April when Aysia Cortez'
                ' beat her by unanimous decision at XFC 54. She enters the matchup at 3–1.'
                '\n\nKelly has a chance to put two wins together again. Stricker is looking for her first win'
                ' since July 2025. Their bout is on the main card, which XFC says will stream on UFC Fight'
                ' Pass.'
            ),
            'reader_links': [
                ['XFC’s fight card and broadcast announcement',
                 'https://www.globenewswire.com/news-release/2026/12/02/3413888/0/en/xfc-55-features-killer-fight-card-big-finish-to-the-year.html'],
                ['Kelly’s professional record',
                 'https://www.fightmatrix.com/fighter-profile/Annabel%20Kelly/210373/'],
                ['Stricker’s fight history',
                 'https://fightrec.com/fighters/ka/kayla-stricker.html'],
            ],
        },
        'alsaghir-rosales-xfc-55-las-vegas': {
            'published_at': '2026-12-08T23:24:05+00:00',
            'published_on': '2026-12-08',
            'type': 'Card preview',
            'title': 'Unbeaten Abe Alsaghir Returns to XFC Against Jacob Rosales',
            'summary': (
                'Alsaghir made his amateur debut with XFC in 2021. He returns as a '
                '9–0 pro for the Dec. 17 lightweight main event at Sam’s Town Live.'
            ),
            'body': (
                'Abe Alsaghir earned his ninth professional win by split decision '
                'over Fabrizio Escarrega at the UFC Apex in August. It was only the '
                'second time he had needed the judges as a pro. On Dec. 17 he fights '
                'in Las Vegas again, headlining XFC 55 against Jacob Rosales at '
                'Sam’s Town Live.\n\n'
                'The promotion is familiar to Alsaghir. He made his amateur debut '
                'at XFC Young Guns 4 in 2021 and went 6–0 before turning pro. '
                'Rosales comes in at 17–10 and appeared on Dana White’s Contender '
                'Series in 2019 and 2021. XFC says Rosales has picked up four '
                'stoppage wins since his second appearance and has trained with '
                'Cub Swanson’s Bloodline Combat Sports team since 2024.\n\n'
                'XFC also has Anthony DiLemme against Matt Jones at featherweight '
                'in the co-main event. The Sam’s Town show is the promotion’s '
                'first card on UFC Fight Pass.'
            ),
            'sources': [
                ['XFC 55 announcement and fight card',
                 'https://www.globenewswire.com/news-release/2026/12/02/3413888/0/en/xfc-55-features-killer-fight-card-big-finish-to-the-year.html'],
                ['UFC Contender Series result for Alsaghir',
                 'https://jp.ufc.com/news/dana-whites-contender-series-season-10-week-1-results'],
                ['Fight Matrix record for Rosales',
                 'https://www.fightmatrix.com/fighter-profile/Jacob%20Rosales/125803/'],
            ],
        },
    },
    'wa-wfc-202-emerald-queen': {
        'sevilla-rivera-sanchez-wfc-202-tacoma': {
            'published_at': '2026-12-08T23:59:21+00:00',
            'published_on': '2026-12-08',
            'type': 'Card preview',
            'title': 'Cameron Sevilla-Rivera and Alonzo Sanchez Get a New Date in Tacoma',
            'summary': (
                'A 2025 booking fell through. The two boxers are now listed to meet at Emerald '
                'Queen Casino on Jan. 9.'
            ),
            'body': (
                'Cameron Sevilla-Rivera and Alonzo “Rocky” Sanchez were booked for a WFC '
                'boxing card in Auburn in November 2025. That bout was canceled. They’re now '
                'listed to meet at WFC 202 on Saturday, Jan. 9, at Emerald Queen Casino in '
                'Tacoma.\n\n'
                'Sevilla-Rivera went the distance with Anthony Alvarado at Rogue Valley Rumble '
                '16 in September, losing a unanimous decision. Sanchez, a light heavyweight '
                'from Monmouth, Oregon, trained with Jason Davis at Young Guns Boxing in '
                'Vancouver, Washington, according to The Boxing Hour’s profile of his early '
                'professional career. He also has a recorded stoppage win over Idrees Wasi.\n\n'
                'The Jan. 9 card brings pro boxing back to Emerald Queen, where Josue Cadena '
                'and Sandro Singson are also scheduled to meet. The venue lists a 7 p.m. '
                'Pacific start.'
            ),
            'sources': [
                ['WFC 202 matchup reporting',
                 'https://fajador.com/wfc-202-tacoma-sevilla-rivera-battles-sanchez-live/'],
                ['Emerald Queen Casino event listing',
                 'https://emeraldqueen.com/entertainment/the-main-event-wfc'],
                ['Alonzo Sanchez bout history and canceled 2025 booking',
                 'https://www.nextknockout.com/fighters/alonzo-sanchez-291225'],
                ['Sevilla-Rivera’s boxing record',
                 'https://greyball.com/fighters/cameron-sevilla-rivera-63945?from=cagesport-52-31644'],
                ['The Boxing Hour’s Sanchez profile',
                 'https://theboxinghour.com/2025/08/promising-prospect-rocky-sanchez/'],
                ['The Boxing Hour’s report of the Wasi stoppage',
                 'https://theboxinghour.com/author/mario-ortega-jr/?print=print-search'],
            ],
        },
        'cadena-singson-wfc-202-tacoma-boxing': {
            'published_at': '2026-12-08T23:24:05+00:00',
            'published_on': '2026-12-08',
            'type': 'Card preview',
            'title': 'Josue Cadena and Sandro Singson Return to Emerald Queen Casino',
            'summary': (
                'Both boxers fought at Emerald Queen in August. They are now '
                'scheduled to meet over six rounds at WFC 202 on Jan. 9.'
            ),
            'body': (
                'Josue Cadena needed one round to knock out Khary Williams at '
                'Emerald Queen Casino in August. Sandro Singson went four rounds '
                'on the same card. The two are now scheduled to face each other '
                'on Jan. 9 when World Fighting Championships brings pro boxing '
                'back to Tacoma.\n\n'
                'Weekly Volcano reported that the Williams knockout moved Cadena '
                'to 9–1 with six knockouts. He has already won a six-round '
                'decision at the same venue, against David Reyes in June 2025. '
                'Singson beat Augustin Tovar by majority decision in August, '
                'with two judges scoring the bout 39–37 and one scoring it even.\n\n'
                'The announced card also pairs heavyweights Nick Mills and Ryan '
                'Bailey in a four-round bout. Emerald Queen’s ticket listing '
                'gives a 7 p.m. Pacific start on Saturday, Jan. 9.'
            ),
            'sources': [
                ['WFC upcoming events', 'https://www.wfcfights.com/events'],
                ['Emerald Queen event listing', 'https://www.ticketmaster.com/event/0F006565C397BE9B'],
                ['WFC 202 matchup reporting', 'https://betnomicsmma.com/research/mma-fighter-pay-history/'],
                ['Weekly Volcano reporting from the August card',
                 'https://weekly-volcano.com/hernandez-scores-second-round-technical-knockout-at-eqc/'],
                ['FightAnnex record for Cadena', 'https://fightannex.com/fighters/josue-cadena'],
                ['FightAnnex record for Singson', 'https://fightannex.com/en/fighters/sandro-singson'],
            ],
        },
    },
    'tx-peak-fighting-56': {
        'joy-sheppard-marilyn-perez-five-rounds-frisco': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Marilyn Perez Gets a Five-Round Booking at Peak 56',
            'summary': (
                'Perez is 2–0 under the Peak banner and is listed against Joy Sheppard in Frisco.'
            ),
            'body': (
                'Marilyn Perez picked up her first two wins on Peak Fighting cards, beating Jessica Smith '
                'at PFC 52 and Essence Capers at PFC 53. On Jan. 23, the Richardson fighter is booked '
                'against Joy Sheppard at bantamweight. The matchup is listed for five rounds on the '
                'Frisco card.\n\n'
                'That gives Sheppard and Perez a different fight to prepare for than the three-round '
                'bookings elsewhere on the bill. The first exchange won’t tell you whether either can '
                'keep winning rounds late. If they get that far, the fourth and fifth are the most '
                'interesting part of a booking that takes place just a short drive from Perez’s hometown.'
            ),
        },
        'lopes-mcdaniel-peak-fighting-56-frisco': {
            'published_at': '2026-12-08T23:24:05+00:00',
            'published_on': '2026-12-08',
            'type': 'Card preview',
            'title': 'Rodrigo Lopes Faces Aaron McDaniel at Peak Fighting 56 in Frisco',
            'summary': (
                'Lopes scored a 55-second submission at Peak 51. He meets McDaniel '
                'on the Jan. 23 card at Fifth Third Arena.'
            ),
            'body': (
                'Rodrigo Lopes Martins will fight for Peak in Frisco again on '
                'Jan. 23. He previously faced Achraf Abdeddine there on Peak 50, '
                'then submitted Abbas Mounshed in 55 seconds at Peak 51. Peak '
                'Fighting has announced Aaron McDaniel as his opponent for PFC 56.\n\n'
                'McDaniel got his first professional win by stopping Edward '
                'Lavallie in the first round at CFFC 146 in September 2025. He '
                'then lost a unanimous decision to Quincy Evans at Fury FC 113. '
                'Fight Matrix lists McDaniel at 1–2. Lopes has two recorded '
                'pro wins by submission, while McDaniel’s pro win came by strikes.\n\n'
                'The promotion lists a 5 p.m. Central start at Fifth Third Arena. '
                'Combat Registry also lists separate professional and amateur '
                'cards for the Frisco show.'
            ),
            'sources': [
                ['Peak Fighting matchup announcement and start time', 'https://www.peakfighting.com/'],
                ['Peak Fighting Frisco event announcement',
                 'https://www.peakfighting.com/news/peak-fighting-championship-makes-its-first-stop-of-2027-in-frisco-texas'],
                ['Sherdog results for Lopes Martins', 'https://www.sherdog.com/fighter/Rodrigo-Lopes-Martins-449172'],
                ['Fight Matrix record for McDaniel', 'https://www.fightmatrix.com/fighter-profile/Aaron%20McDaniel/281161/'],
                ['Combat Registry pro card', 'https://combatreg.com/events/PFC-56:04a983f4-16f3-47f5-a781-e06b78a99ff2'],
            ],
        },
    },
    'az-rage-in-the-cage-2026-12-11': {
        'solaita-jackson-rage-in-the-cage-phoenix': {
            'published_at': '2026-12-08T23:59:21+00:00',
            'published_on': '2026-12-08',
            'type': 'Card preview',
            'title': 'Isaiah Solaita Meets Isaiah Jackson After Two Wins in New Mexico',
            'summary': (
                'Solaita went the distance in March and won by first-round knockout in August. '
                'He faces Jackson in Phoenix on Dec. 11.'
            ),
            'body': (
                'Isaiah Solaita’s two wins on Anthony Pettis FC cards this year tested him '
                'over very different distances. In March, he went the distance to beat Juwan '
                'Williams-Smith by unanimous decision at APFC 22. In August, he knocked out '
                'Parker Ford in the first round at APFC 25 in Albuquerque. Next comes a trip '
                'to Phoenix to face Isaiah Jackson at Rage in the Cage on Friday, Dec. 11.\n\n'
                'Solaita’s amateur record also includes a first-round TKO on a Kingdom Fight '
                'League card in El Paso. The Texas commission lists him out of Alamogordo, New '
                'Mexico, for that bout. A win in Phoenix would add a third state to that run '
                'of documented results.\n\n'
                'Rage in the Cage lists Jackson on its official card, and Combat Registry '
                'lists their catchweight bout for three rounds. The show at Stratus Event '
                'Center features MMA and Muay Thai, with the first fight scheduled for 7 p.m. '
                'Arizona time.'
            ),
            'sources': [
                ['Rage in the Cage fight card',
                 'https://rageinthecage.com/fight-card.html'],
                ['Combat Registry Phoenix lineup',
                 'https://combatreg.com/events/Rage-in-the-cage:33032dd9-9411-49a0-b301-bc27304913dc'],
                ['Sherdog’s Solaita fight history',
                 'https://www.sherdog.com/fighter/Isaiah-Solaita-457361'],
                ['Combat Registry APFC 22 results',
                 'https://combatreg.com/events/APFC-22-New-Mexico-Fight-Night-III:703a11a6-a6c6-4edf-9608-230f28734936'],
                ['Texas commission results',
                 'https://www.tdlr.texas.gov/sports/results/08-23-25-3525-kingdom-fight-league-el-paso.pdf#page=3'],
            ],
        },
        'zazueta-cox-rage-in-the-cage-phoenix': {
            'published_at': '2026-12-08T23:49:00+00:00',
            'published_on': '2026-12-08',
            'type': 'Card preview',
            'title': 'Seve Zazueta Faces Ethen Cox at Rage in the Cage',
            'summary': (
                'After an amateur MMA win in Arizona and a UFC BJJ appearance in '
                'Las Vegas, Zazueta meets Cox in Phoenix on Dec. 11.'
            ),
            'body': (
                'Seve Zazueta began his amateur MMA career at his former high school. '
                'He won by first-round TKO at Freedom Fight Night 4, according to '
                'Blaze Radio. On Friday, Dec. 11, he faces Ethen Cox at Stratus '
                'Event Center in Phoenix, on a Rage in the Cage card that mixes '
                'MMA and Muay Thai.\n\n'
                'Zazueta spent part of the year on the grappling circuit as well. In '
                'September he faced Mason Stritzel at UFC BJJ 11 in Las Vegas '
                'and lost by second-round submission. Cox is named on both the '
                'promoter’s card and the Combat Registry listing, which schedules '
                'the catchweight matchup for three rounds.\n\n'
                'The Phoenix card also pairs Isaiah Solaita with Isaiah Jackson. '
                'Solaita stopped Parker Ford in the first round at APFC 25 in '
                'Albuquerque in August. Rage in the Cage lists doors at 6 p.m. '
                'and the first fight at 7 p.m. local time.'
            ),
            'sources': [
                ['Rage in the Cage fight card', 'https://rageinthecage.com/fight-card.html'],
                ['Combat Registry bout listings',
                 'https://combatreg.com/events/Rage-in-the-cage:33032dd9-9411-49a0-b301-bc27304913dc'],
                ['Blaze Radio report from Freedom Fight Night 4',
                 'https://www.blazeradioonline.com/article/2026/04/foster-aims-for-ufc-opportunity-after-electric-performance-at-freedom-fight-night-4'],
                ['Official UFC BJJ 11 results',
                 'https://www.ufc.com/news/ufc-bjj-11-musumeci-vs-mitchell-results'],
                ['Southwest Fight News APFC 25 results',
                 'https://swfight.com/events/2026-08-30-apfc-mma-at-isleta-in-albuquerque/'],
            ],
        },
        'qiam-rosenthal-rage-in-the-cage-phoenix': {
            'published_at': '2026-12-08T23:16:41+00:00',
            'published_on': '2026-12-08',
            'type': 'Card preview',
            'title': 'Daizang Qiam Meets Nicolas Rosenthal at Rage in the Cage',
            'summary': (
                'Qiam brings a pair of Tuff-N-Uff wins to a Dec. 11 Phoenix card '
                'that includes both MMA and Muay Thai.'
            ),
            'body': (
                'Daizang Qiam finished Marcus Espinosa in 46 seconds in November 2025, '
                'then went all three rounds to beat Shane Hicks by unanimous decision '
                'in January. Both were amateur wins on Tuff-N-Uff cards. On Friday, '
                'Rage in the Cage lists him opposite Nicolas Rosenthal at Stratus '
                'Event Center in Phoenix.\n\n'
                'Isaiah Solaita also appears on the Phoenix lineup, opposite Isaiah '
                'Jackson. Solaita won a unanimous amateur decision against Juwan '
                'Williams-Smith at APFC 22 in New Mexico in March. He also has a '
                'first-round stoppage on his record from Kingdom Fight League in '
                'El Paso. Combat Registry lists the Jackson matchup as a '
                'three-round catchweight bout.\n\n'
                'Rage in the Cage advertises 18 matchups across MMA and Muay Thai. '
                'The Arizona Department of Gaming lists a 7 p.m. local start.'
            ),
            'sources': [
                ['Rage in the Cage fight card', 'https://rageinthecage.com/fight-card.html'],
                ['Arizona Department of Gaming calendar', 'https://gaming.az.gov/about/calendar'],
                ['Sherdog amateur results for Qiam', 'https://www.sherdog.com/fighter/Daizang-Qiam-465205'],
                ['Combat Registry Phoenix card',
                 'https://combatreg.com/events/Rage-in-the-cage:33032dd9-9411-49a0-b301-bc27304913dc'],
                ['Combat Registry APFC 22 results',
                 'https://combatreg.com/events/APFC-22-New-Mexico-Fight-Night-III:703a11a6-a6c6-4edf-9608-230f28734936'],
                ['Texas commission Kingdom Fight League results',
                 'https://www.tdlr.texas.gov/sports/results/08-23-25-3525-kingdom-fight-league-el-paso.pdf#page=3'],
            ],
        },
    },
    'id-front-street-fights-37': {
        'travis-arellano-derek-meunier-late-knockout-boise': {
            'published_at': '2026-12-22T18:38:19+00:00',
            'published_on': '2026-12-22',
            'type': 'Event recap',
            'title': 'Travis Arellano Saved Boise’s Main-Event Finish for Round Three',
            'summary': (
                'Arellano knocked out Derek Meunier with 1:28 left in their catchweight bout. Now his next '
                'assignment could tell us where he fits.'
            ),
            'body': (
                'Travis Arellano and Derek Meunier had already gone into the final round at Idaho Central '
                'Arena when Arellano ended their fight. The knockout came at 3:32 of Round 3 on Dec. 18. '
                'Front Street Fights 37 had opened up plenty of room for early finishes, but the main '
                'event made Boise wait.\n\n'
                'Reese Bandurraga stopped Khary Williams in 45 seconds and Branden Tupou stopped Kiyren '
                'McKee in the first round. Arellano’s win had a different clock attached to it. He could '
                'still get a finish after fighting well into the third. There was still 1:28 on the clock '
                'when he took the judges out of it.\n\n'
                'The interesting wrinkle on the next booking is the weight. This one was listed at '
                'catchweight. If Front Street brings Arellano back as a headliner, putting him in a '
                'defined division against someone on a run would give the result a clearer place in his '
                'career. If he takes another catchweight fight, the opponent probably tells us more than '
                'the number on the scale.\n\n'
                'Either way, Arellano has an answer for anyone who books him expecting an easier third '
                'round. The best part of getting him back in Boise would be finding out what he does with '
                'that reputation.'
            ),
        },
        'stoff-taylor-front-street-fights-37': {
            'published_at': '2026-12-08T23:59:21+00:00',
            'published_on': '2026-12-08',
            'type': 'Card preview',
            'title': 'Dominick Stoff and Lance Taylor Meet After Winning on the Same Boise Card',
            'summary': (
                'Stoff and Taylor each won at Front Street Fights 31. They meet in a '
                'lightweight bout on Dec. 18.'
            ),
            'body': (
                'Dominick Stoff and Lance Taylor shared the Idaho Central Arena card at Front '
                'Street Fights 31 in May 2025. Stoff submitted Levi Nanney in the second '
                'round. Taylor followed him onto the card and beat Dosamn Liam by split '
                'decision. On Friday, Dec. 18, they return to the Boise arena to fight each '
                'other at Front Street Fights 37.\n\n'
                'Combat Registry lists the new booking as a three-round lightweight bout on '
                'the preliminaries. Sherdog listed Taylor’s win over Liam at welterweight, a '
                'division above the one he’s booked at in Boise. Stoff’s win over Nanney came '
                'at lightweight, the same division as this matchup.\n\n'
                'The arena lists doors at 6 p.m. Mountain and a 7 p.m. start. The card also '
                'includes Derek Meunier against Travis Arellano and a featherweight matchup '
                'between Branden Tupou and Kiyren McKee.'
            ),
            'sources': [
                ['Combat Registry Front Street Fights 37 lineup',
                 'https://combatreg.com/events/Front-Street-Fights-37:7568e585-f0b8-4ff0-8ea0-5ee7abc7c880'],
                ['Sherdog Front Street Fights 31 results',
                 'https://www.sherdog.com/events/FSF-Front-Street-Fights-31-107321'],
                ['Idaho Central Arena event listing',
                 'https://idahocentralarena.com/events/front-street-fights-37/'],
            ],
        },
        'tupou-mckee-front-street-fights-37': {
            'published_at': '2026-12-08T23:49:00+00:00',
            'published_on': '2026-12-08',
            'type': 'Card preview',
            'title': 'Branden Tupou and Kiyren McKee Meet on the Boise Main Card',
            'summary': (
                'Tupou won a five-round amateur title fight in September. '
                'McKee brings a string of stoppages to their Dec. 18 matchup.'
            ),
            'body': (
                'Branden Tupou went five rounds with Chris Ventura for the amateur '
                'featherweight title at Fierce FC 52 in September and won a unanimous '
                'decision. On Friday, Dec. 18, he meets Kiyren McKee on the Front '
                'Street Fights 37 main card at Idaho Central Arena in Boise. Combat '
                'Registry lists their featherweight bout for three rounds.\n\n'
                'McKee, who trains with War Eagles and Wolves Den in Cape Girardeau, '
                'Missouri, stepped in on short notice against Austin Hayes at Synergy '
                'FC 29 in June and won by second-round TKO. His amateur results also '
                'include a first-round stoppage of Nuriel Henry and a unanimous '
                'decision over Chad Hinton. Those wins give Boise fans a look at a '
                'fighter who has won both early and on the scorecards.\n\n'
                'The card is headlined by Derek Meunier and Travis Arellano '
                'at catchweight. Idaho Central Arena lists a 7 p.m. Mountain start.'
            ),
            'sources': [
                ['Combat Registry Front Street Fights 37 lineup',
                 'https://combatreg.com/events/Front-Street-Fights-37:7568e585-f0b8-4ff0-8ea0-5ee7abc7c880'],
                ['Idaho Central Arena event listing',
                 'https://idahocentralarena.com/events/front-street-fights-37/'],
                ['Fierce FC 52 results', 'https://mmaelo.com/event?id=ec4216b66d26d1e26fe6d7b91cfd3b22'],
                ['Synergy FC fighter brief for McKee', 'https://synergy.mmafutures.com/roster/kiyrenmckee'],
            ],
        },
        'meunier-arellano-front-street-fights-37': {
            'published_at': '2026-12-08T23:16:41+00:00',
            'published_on': '2026-12-08',
            'type': 'Card preview',
            'title': 'Derek Meunier Draws Travis Arellano at Front Street Fights 37',
            'summary': (
                'Both fighters have first-round stoppages on their records. They meet '
                'in a scheduled catchweight bout in Boise on Dec. 18.'
            ),
            'body': (
                'Derek Meunier opened his pro career with a first-round stoppage of '
                'Zarek Jackson and followed it with another against Jhay Boyd. He then '
                'went the distance in losses to Mark Hussey and Andrew Alvara on '
                'Anthony Pettis FC cards. Combat Registry lists the three-round bout '
                'with Travis Arellano on the Front Street Fights 37 card at Idaho '
                'Central Arena.\n\n'
                'Arellano knocked out Koery Windham at 2:20 of the first round on '
                'an LFA card in El Paso in August 2023, according to Texas commission '
                'results. He went on to headline FightWorld MMA 33 against Ty Miller. '
                'The Boise booking gives him another opponent with a record of early finishes.\n\n'
                'Idaho Central Arena lists doors at 6 p.m. and fights at 7 p.m. Mountain '
                'on Friday, Dec. 18.'
            ),
            'sources': [
                ['Idaho Central Arena event listing',
                 'https://idahocentralarena.com/events/front-street-fights-37/'],
                ['Combat Registry event card',
                 'https://combatreg.com/events/Front-Street-Fights-37:7568e585-f0b8-4ff0-8ea0-5ee7abc7c880'],
                ['Fight Matrix record for Meunier',
                 'https://www.fightmatrix.com/fighter-profile/Derek%20Meunier/254640/'],
                ['Texas commission LFA results',
                 'https://www.tdlr.texas.gov/sports/results/08-04-23-43270-LFA-EL-PASO.pdf#page=2'],
                ['FightBook MMA coverage of FightWorld MMA 33',
                 'https://www.fightbookmma.com/fightworld-mma-33-arellano-vs-miller-fight-card-and-start-times/'],
            ],
        },
    },
    'mo-fac-37': {
        'hernandez-young-fac-37-independence': {
            'published_at': '2026-12-08T23:59:21+00:00',
            'published_on': '2026-12-08',
            'type': 'Card preview',
            'title': 'Ralph Hernandez III Faces FAC Veteran Davi Young in Independence',
            'summary': (
                'The unbeaten Hernandez meets an experienced FAC fighter in the Dec. 12 '
                'professional opener.'
            ),
            'body': (
                'Ralph Hernandez III has already won on an LFA card this year. He stopped '
                'Jeremiah Huff late in the first round at LFA 231 in April, then stopped '
                'Raymond Bushnell in the second at Midwest Fight League in June. The unbeaten '
                'Hernandez meets Davi Young in the professional opener of FAC 37 on Saturday, '
                'Dec. 12, at Cable Dahmer Arena in Independence.\n\n'
                'Young has already fought near the top of an FAC card. He met Zach Long in the '
                'FAC 27 co-main event and has ten recorded professional bouts. Hernandez has '
                'made his own run through Midwest shows. Saturday brings him to the same '
                'promotion where he fought as an amateur.\n\n'
                'Fighting Alliance Championship lists the first bell at 7 p.m. Central. Jonah '
                'Andrews and Ira Lukowsky are also scheduled to meet on the professional card, '
                'with Spectation Sports carrying the event.'
            ),
            'sources': [
                ['FAC 37 official lineup',
                 'https://facmma.com/events'],
                ['Hernandez’s professional fight history',
                 'https://fightrec.com/fighters/ra/ralph-hernandez-iii.html'],
                ['Young’s professional fight history',
                 'https://www.sherdog.com/fighter/Davi-Young-293711'],
                ['LFA 231 results',
                 'https://www.sherdog.com/events/LFA-231-Lozej-vs-Ibarra-111871'],
                ['Spectation Sports’ FAC 27 bout order',
                 'https://spectationsports.com/articles/betting-picks-fac-27-young-vs-grant'],
            ],
        },
        'andrews-lukowsky-fac-37-independence': {
            'published_at': '2026-12-08T23:16:41+00:00',
            'published_on': '2026-12-08',
            'type': 'Card preview',
            'title': 'Unbeaten Jonah Andrews Faces Ira Lukowsky at FAC 37',
            'summary': (
                'Andrews is 5–0 after a July decision win. Lukowsky brings former '
                'Titan FC title experience to the Dec. 12 co-main event in Independence.'
            ),
            'body': (
                'Jonah Andrews went all three rounds with Michael Billups in July '
                'and left FAC 35 with a unanimous decision and a 5–0 record. He is '
                'back on a Fighting Alliance Championship card Saturday, in the '
                'professional co-main event against Ira Lukowsky at Cable Dahmer Arena.\n\n'
                'Lukowsky won the vacant Titan FC bantamweight title in 2021 by '
                'knocking out Alberto Montes 17 seconds into the second round. '
                'He enters this matchup at 3–4, according to Spectation Sports, which '
                'also reported that one of those losses came against Lucas Da Costa, '
                'a training partner of Andrews. Andrews told the broadcaster he wants '
                'a finish after going the distance against Billups.\n\n'
                'FAC 37 is scheduled to start at 7 p.m. Central in Independence. The '
                'promotion lists Spectation Sports as the broadcaster and Ralph '
                'Hernandez against Davi Young as the professional card opener.'
            ),
            'sources': [
                ['Fighting Alliance Championship event listing', 'https://facmma.com/events'],
                ['Spectation Sports interview with Andrews',
                 'https://spectationsports.com/articles/opportunity-will-be-within-reach-after-fac-37'],
                ['Titan FC 73 title result', 'https://mmasucka.com/news/titan-fc-73-results/'],
                ['Florida Athletic Commission Titan FC 73 results',
                 'https://www2.myfloridalicense.com/pro/sbc/documents/12-17-2021-Titan_FC_MMA_Results_without_med.pdf#page=2'],
            ],
        },
    },
    'or-rumble-at-the-roseland-136': {
        'alshujery-davtyan-roseland-lightweight-title': {
            'published_at': '2026-12-08T23:59:21+00:00',
            'published_on': '2026-12-08',
            'type': 'Card preview',
            'title': 'Bilal Alshujery and Michael Davtyan Fight for Portland’s Amateur Lightweight Belt',
            'summary': (
                'Alshujery returns to the Roseland after an August stoppage. Davtyan brings an '
                'extensive grappling background to the Dec. 12 bout.'
            ),
            'body': (
                'Bilal Alshujery stopped Gabriel Teran in the third round at the Roseland '
                'Theater in August. On Saturday, Dec. 12, he returns to the same Portland '
                'venue to face Michael Davtyan for the vacant amateur lightweight title at '
                'Rumble at the Roseland 136.\n\n'
                'Davtyan trains with Mutual Combat Sports in Mountlake Terrace, Washington. In '
                'January, he beat Zizi Smith on points at GRAP Washington State, one of '
                'several no-gi wins in his published grappling record. The title bout takes '
                'him to the theater where Alshujery has already won in MMA.\n\n'
                'The lightweight belt is one of four amateur titles on the updated card. The '
                'Roseland Theater lists doors at 6 p.m. Pacific and fights at 7 p.m.'
            ),
            'sources': [
                ['Updated Roseland 136 fight card',
                 'https://betnomicsmma.com/news/'],
                ['Roseland Theater event listing',
                 'https://roselandpdx.com/event/rumble-at-the-roseland-136/roseland-theater/portland-oregon/'],
                ['Alshujery’s August result against Teran',
                 'https://allcombats.com/fighter/gabriel-teran'],
                ['Davtyan’s grappling results',
                 'https://jits.gg/fighter/michael-davtyan-161776'],
                ['Sway City interview with Davtyan',
                 'https://www.youtube.com/watch?v=QI57HzuEUFs'],
            ],
        },
        'shaner-velasquez-rumble-at-the-roseland-136': {
            'published_at': '2026-12-08T23:49:00+00:00',
            'published_on': '2026-12-08',
            'type': 'Card preview',
            'title': 'Jason Shaner Meets Mardin Velasquez in Portland’s Flyweight Co-Main',
            'summary': (
                'Shaner returns to the Roseland Theater a year after submitting '
                'Ryan Kim there. Velasquez has submission wins of his own in Cage Fury.'
            ),
            'body': (
                'Jason Shaner has won in championship bouts at the Roseland Theater '
                'and as a professional on the same stage. Almost a year after he '
                'submitted Ryan Kim in the third round at Rumble 130, he returns to '
                'the Portland venue to face Mardin Velasquez in the flyweight '
                'co-main event of Rumble at the Roseland 136 on Saturday, Dec. 12.\n\n'
                'Velasquez submitted Nick Gebhard in the first round at Cage Fury '
                '129 in 2024 and Nezzar Dimes in the third round at Cage Fury 140 '
                'in 2025. Shaner also has a late finish on his record at the '
                'Roseland, so both fighters have shown they can bring a fight to '
                'a close after it reaches the third round.\n\n'
                'The co-main event is part of a card that features four amateur '
                'title fights, including Aiden Favorite against Jeremy Pereira '
                'for a vacant flyweight belt. The Roseland Theater lists a '
                '7 p.m. Pacific start.'
            ),
            'sources': [
                ['Updated Roseland 136 lineup', 'https://betnomicsmma.com/news/'],
                ['Roseland Theater event listing',
                 'https://roselandpdx.com/event/rumble-at-the-roseland-136/roseland-theater/portland-oregon/'],
                ['Caged Promotions Rumble at the Roseland 123 results',
                 'https://www.cagedpromotions.com/_files/ugd/48a966_ea115f0f00b94fdaafa8b24d0d20769d.pdf#page=1'],
                ['Caged Promotions Rumble at the Roseland 130 results',
                 'https://www.cagedpromotions.com/_files/ugd/48a966_4d1afc456269482c9d25128b3c639bda.pdf#page=1'],
                ['Fight Matrix fight history for Velasquez',
                 'https://www.fightmatrix.com/fighter-profile/Mardin%20Velasquez/254997/'],
            ],
        },
        'plympton-conway-rumble-at-the-roseland-136': {
            'published_at': '2026-12-08T23:16:41+00:00',
            'published_on': '2026-12-08',
            'type': 'Card preview',
            'title': 'Robert Plympton Gets Christopher Conway at Rumble at the Roseland 136',
            'summary': (
                'The unbeaten Portland fighter returns to the Roseland Theater on '
                'Dec. 12 against a new opponent in the middleweight main event.'
            ),
            'body': (
                'Robert Plympton’s second pro win came 12 seconds into the second '
                'round against Mitch Olsen at the Roseland Theater in August. His '
                'first had come by submission against Idrees Wasi. The Team Quest '
                'Portland fighter is 2–0 as he returns to the same theater on '
                'Saturday to face Christopher Conway, who stepped in for Abasi Young.\n\n'
                'Conway enters at 1–2. His most recent recorded fight went the '
                'distance against Cole Barnard on a Cage Fury card in March, where '
                'Barnard took a unanimous decision. Conway’s only pro win also '
                'came by stoppage, so the middleweight main event pairs two fighters '
                'who have yet to win a decision as professionals.\n\n'
                'The updated card also lists a professional flyweight bout between '
                'Jason Shaner and Mardin Velasquez and an amateur lightweight title '
                'fight between Bilal Alshujery and Michael Davtyan. Fights are '
                'scheduled for 7 p.m. Pacific at the Roseland Theater.'
            ),
            'sources': [
                ['Roseland Theater event listing',
                 'https://roselandpdx.com/event/rumble-at-the-roseland-136/roseland-theater/portland-oregon/'],
                ['Updated Portland fight card', 'https://betnomicsmma.com/events/oregon/'],
                ['Reporting on the late lineup changes', 'https://betnomicsmma.com/research/mma-fighter-pay-history/'],
                ['Sherdog fight history for Plympton', 'https://www.sherdog.com/fighter/Robert-Plympton-410639'],
                ['FightRec fight history for Conway', 'https://fightrec.com/fighters/ch/christopher-conway.html'],
            ],
        },
    },
    'tx-fury-fc-127': {
        'engbrock-alderete-fury-127-dallas': {
            'published_at': '2026-12-08T23:59:21+00:00',
            'published_on': '2026-12-08',
            'type': 'Card preview',
            'title': 'Ian Engbrock and Jay Alderete Meet for Fury’s Bantamweight Title',
            'summary': (
                'Engbrock comes off a September win. Alderete brings experience from Fury’s '
                'Challenger Series to Jan. 15 in Dallas.'
            ),
            'body': (
                'Ian Engbrock spent three rounds with Eduardo Anaya at Fury FC 124 in '
                'September and took a unanimous decision. The promotion has now paired him '
                'with Jay Alderete for its bantamweight belt at Fury FC 127. The fight is '
                'scheduled for Friday, Jan. 15, at Gilley’s Dallas.\n\n'
                'Alderete has already won under the Fury banner. His record includes a victory '
                'over Isaac Vasquez at Challenger Series 15. Engbrock fought his September '
                'matchup at featherweight, so the Dallas booking puts him in a lighter '
                'division with a belt at stake. Both fighters have experience on Fury cards '
                'heading into the title bout.\n\n'
                'Fury also advertises the flyweight title fight between Ricky Rojas and '
                'Roybert Echeverria on the Dallas card. The promoter lists preliminaries at '
                '5:15 p.m. Central and the main card at 8 p.m.'
            ),
            'sources': [
                ['Fury FC official schedule',
                 'https://www.furyfc.tv/events'],
                ['Fury’s bantamweight title announcement',
                 'https://www.furyfc.tv/'],
                ['Fury FC 124 results',
                 'https://www.furyfc.tv/past'],
                ['Engbrock–Anaya result and weight class',
                 'https://mmaelo.com/fighters/3432706'],
                ['Sherdog’s Alderete fight history',
                 'https://www.sherdog.com/fighter/Jay-Alderete-445686'],
            ],
        },
        'rojas-echeverria-fury-127-dallas': {
            'published_at': '2026-12-08T23:16:41+00:00',
            'published_on': '2026-12-08',
            'type': 'Card preview',
            'title': 'Ricky Rojas Meets Roybert Echeverria for Fury’s Flyweight Title',
            'summary': (
                'The 7–0 Fort Worth fighter faces a veteran with UFC experience at '
                'Fury FC 127 in Dallas on Jan. 15.'
            ),
            'body': (
                'Ricky Rojas put together three wins on Fury cards in 2026. He '
                'outpointed Javier Cepeda in Dallas and Nick Piccininni in Houston, '
                'then stopped German Orpineda in the second round back in Dallas in '
                'August. The unbeaten Fort Worth flyweight returns to Gilley’s '
                'Dallas to meet Roybert Echeverria on Jan. 15 with the Fury title at stake.\n\n'
                'Echeverria went through The Ultimate Fighter 33 and has fought in '
                'the UFC. He returned to the regional circuit in 2026 and submitted '
                'Diego Silva in the first round of a September bout in Miami. '
                'Sherdog lists Echeverria at 11–3, with eight of his wins coming '
                'inside the distance. Rojas will have a chance to turn his recent '
                'run of Fury wins into a championship against a fighter with '
                'twice as many pro bouts.\n\n'
                'Fury also advertises Ian Engbrock against Jay Alderete for its '
                'bantamweight title and Elijah Johns against Devon Dixon at lightweight.'
            ),
            'sources': [
                ['Fury FC official matchup announcement', 'https://www.furyfc.tv/events'],
                ['Fight Matrix event listing', 'https://www.fightmatrix.com/upcoming-events/Fury-FC-127-Fury-Fighting-Championship-127/115188/'],
                ['Rojas bout history from Texas commission results', 'https://pxl8.io/ricky-rojas'],
                ['UFC fighter profile for Echeverria', 'https://www.ufc.com/athlete/roy-echeverria'],
                ['Sherdog fight history for Echeverria', 'https://www.sherdog.com/fighter/Roybert-Echeverria-317187'],
                ['Sherdog result for Echeverria vs. Silva',
                 'https://www.sherdog.com/events/The-Halo-8-Man-Tournament-114518'],
            ],
        },
    },
    'wa-coga-95': {
        'patrick-benson-charon-spain-main-event-coga-95-recap': {
            'published_at': '2026-12-22T18:38:19+00:00',
            'published_on': '2026-12-22',
            'type': 'Event recap',
            'title': 'Patrick Benson Won a COGA 95 Main Event That Came Together Late',
            'summary': (
                'Benson and Charon Spain had different opponents on earlier listings. They wound up '
                'closing the show in Suquamish.'
            ),
            'body': (
                'The matchup on our COGA 95 preview was Charon Spain against Malique Lee. By fight night, '
                'Spain was across from Patrick Benson in the main event at Clearwater. Lee still fought, '
                'against Evian Rodriguez. It was the kind of reshuffle that can send a fight-night program '
                'straight to the recycling bin.\n\n'
                'Benson had been lined up to face Santiago Guzman. With Guzman out, Benson drew Spain and '
                'won by first-round submission. COGA presented Benson with its BMF belt. Spain had already '
                'won twice at Clearwater that year, both by first-round submission. That was a real reason '
                'to think the late switch could go either way.\n\n'
                'There was a separate championship result on the card. Cameron Cartier submitted Angelina '
                'Calpito in the second round of their amateur flyweight fight. Fans who had circled that '
                'pairing early got the matchup they expected and a new champion to follow.\n\n'
                'What would make the next COGA card especially interesting is a clean run at the fight '
                'Benson was supposed to have. If he and Guzman get booked again, the same pairing carries '
                'a different weight after Suquamish. A fresh challenger for Benson or a first defense for '
                'Cartier would give the promotion two other places to go.'
            ),
        },
        'charon-spain-has-made-quick-work-of-clearwater': {
            'published_at': '2026-12-17T04:58:04+00:00',
            'published_on': '2026-12-16',
            'type': 'Card preview',
            'title': 'Charon Spain Has Made Quick Work of Clearwater This Year',
            'summary': (
                'After two first-round submissions at Clearwater this year, Spain is listed against Malique Lee '
                'at COGA 95.'
            ),
            'body': (
                'Charon Spain needed 29 seconds to submit Dustin Praxedes at Clearwater in February. In May, he '
                'came back to the same venue and submitted Dylan Aparis before the first round ended. Now '
                'Spectation Sports lists the Yakima veteran against Malique Lee at COGA 95 on Dec. 19.'
                '\n\nLee has already won on a Combat Games card this year. He took a unanimous decision over '
                'Makinde Adeyemi at COGA 90 in January, then went three rounds with Alex Martinez in a July '
                'decision loss. Spain’s two Clearwater wins show how quickly a fight there can end. Lee’s '
                'recent bouts give this one a different question. What happens if Spain has to work into the '
                'second and third rounds?'
                '\n\nSpain has fought across the Northwest for years and has also competed in bare-knuckle '
                'boxing. His two trips to Clearwater this year ended the same way, by rear-naked choke in the '
                'first round. That’s the piece of tape worth pulling up before Saturday.'
            ),
        },
        'cartier-calpito-coga-95-flyweight-title': {
            'published_at': '2026-12-09T21:22:22+00:00',
            'published_on': '2026-12-09',
            'type': 'Card preview',
            'title': 'Cameron Cartier and Angelina Calpito Meet for the COGA Flyweight Title',
            'summary': (
                'Cartier and Calpito meet for the amateur flyweight belt on Dec. 19 at '
                'Suquamish Clearwater Casino Resort.'
            ),
            'body': (
                'Cameron Cartier won her amateur MMA debut in Salt Lake City. Angelina '
                'Calpito has already picked up wins on Hawaii’s X-1 circuit. The two '
                'flyweights meet for the Combat Games amateur title on Saturday, Dec. 19, at '
                'Suquamish Clearwater Casino Resort.\n\n'
                'Cartier’s debut came against Nakia August at Fierce Challenger Series 18 in '
                'November 2025. She won by second-round TKO. The promotion’s event program '
                'listed her with Muay Thai experience going into that bout, and she has since '
                'competed at the UFC BJJ Open in Phoenix. Calpito, who has represented '
                'Prodigy Training Center, took a unanimous decision over Mahina Denis at X-1 '
                '63 and beat Thalia Lewi-Ohashi at X-1 67. Those results give the title bout '
                'two distinct backstories, one from the Utah regional circuit and the other '
                'from Hawaii.\n\n'
                'Combat Games lists doors at 4 p.m. Pacific and the first in-person fights at '
                '6 p.m. for COGA 95, also billed as Battle at the Bay.'
            ),
            'sources': [
                ['COGA 95 event times',
                 'https://www.coga.tv/events/coga-95'],
                ['Washington bout lineup',
                 'https://hotdogfighting.com/regional/events/wa-coga-95'],
                ['Cartier’s amateur debut result',
                 'https://www.nextknockout.com/events/fierce-challenger-series-18-285774'],
                ['Cartier’s grappling results',
                 'https://www.trackbjj.net/athlete/1137127'],
                ['X-1 63 results',
                 'https://x1events.com/x1-63-battle-at-the-barracks-7/'],
                ['X-1 67 results',
                 'https://x1events.com/x-1-67-battle-at-the-barracks-11-official-results/'],
            ],
        },
        'smith-moerchen-coga-95-suquamish': {
            'published_at': '2026-12-09T21:22:22+00:00',
            'published_on': '2026-12-09',
            'type': 'Card preview',
            'title': 'Jassiah Smith and Leonard Moerchen Return to Clearwater for COGA 95',
            'summary': (
                'Two Combat Games veterans meet at 170 pounds on the Dec. 19 Battle at the '
                'Bay card.'
            ),
            'body': (
                'Jassiah Smith went all three rounds with Kevin Gutierrez at Suquamish '
                'Clearwater Casino Resort in September. The judges split, and Gutierrez took '
                'the decision. Smith returns to the same venue on Saturday, Dec. 19, to meet '
                'Leonard “Lenny” Moerchen in an amateur welterweight bout at COGA 95.\n\n'
                'Smith fights out of Bremerton and has a prior Combat Games win over Landon '
                'Allen. Moerchen also has a result to build on at Clearwater. He took a '
                'unanimous decision over Chevy Walker there at COGA 89 in November 2025. His '
                'record also includes a third-round stoppage of Abdel El Khaoudi at COGA 81. '
                'Both fighters have already had to go the distance on Combat Games cards, and '
                'both have won in the promotion.\n\n'
                'Their 170-pound bout is part of Battle at the Bay, which also features '
                'Cameron Cartier against Angelina Calpito for the amateur flyweight title. '
                'Combat Games lists the first in-person fights at 6 p.m. Pacific.'
            ),
            'sources': [
                ['COGA 95 bout lineup',
                 'https://hotdogfighting.com/regional/events/wa-coga-95'],
                ['Combat Games event schedule',
                 'https://www.coga.tv/events/coga-95'],
                ['Smith’s amateur fight history',
                 'https://www.sherdog.com/fighter/Jassiah-Smith-425422'],
                ['Smith’s Bremerton profile',
                 'https://greyball.com/fighters/jassiah-smith-47583'],
                ['Moerchen’s COGA 89 result',
                 'https://www.sherdog.com/events/COGA-89-Combat-Games-110171'],
                ['Moerchen’s COGA 81 result',
                 'https://www.clinchteam.com/en/event/coga-81-battle-at-the-bay-887t2SMmcxvi'],
            ],
        },
        'andalis-sekrieru-coga-95-suquamish': {
            'published_at': '2026-12-09T21:22:22+00:00',
            'published_on': '2026-12-09',
            'type': 'Card preview',
            'title': 'Matt Andalis Brings a Grappling Résumé to His COGA 95 Bout With Martin Sekrieru',
            'summary': (
                'The British Columbia grappling competitor meets Sekrieru in a 170-pound '
                'amateur MMA bout on Dec. 19.'
            ),
            'body': (
                'Matt Andalis and Martin Sekrieru are listed for a 170-pound amateur MMA bout '
                'on Dec. 19 at COGA 95 in Suquamish. Andalis competes out of Gibson MMA in '
                'British Columbia and brings several years of tournament grappling experience '
                'to the Washington card.\n\n'
                'At a Grappling Industries event in Vancouver, British Columbia, Andalis '
                'submitted Braeden Arbour in a 170-pound no-gi match. He also submitted Von '
                'Riches at the 2025 ADCC Canada Vancouver Open. Those results come from '
                'grappling tournaments, where his record is more extensive than his published '
                'amateur MMA history. Sekrieru’s prior results are sparse in the public '
                'listings, so the bout is an early look at how he handles an opponent with '
                'recorded wins on the mat.\n\n'
                'The fight is scheduled for Suquamish Clearwater Casino Resort. Combat Games '
                'lists doors at 4 p.m. Pacific and the first in-person bouts at 6 p.m.'
            ),
            'sources': [
                ['COGA 95 bout lineup',
                 'https://hotdogfighting.com/regional/events/wa-coga-95'],
                ['Combat Games event schedule',
                 'https://www.coga.tv/events/coga-95'],
                ['Smoothcomp’s Andalis–Arbour result',
                 'https://grapplingindustries.smoothcomp.com/jp/event/8866/schedule/matchlist?embedView=true&page=18'],
                ['Andalis’s grappling record',
                 'https://jitsdex.com/competitor/766615/matt-andalis'],
                ['Published amateur bout-history notes',
                 'https://betnomicsmma.com/regional-picks/'],
            ],
        },
    },
    'wa-northwest-championship-32': {
        'austin-springer-vancouver-northwest-championship-32': {
            'published_at': '2026-12-17T04:58:04+00:00',
            'published_on': '2026-12-16',
            'type': 'Feature',
            'title': 'The UFC Veteran Behind Vancouver’s NorthWest Championship',
            'summary': (
                'Austin Springer owns the Vancouver gym and the promotion staging its 32nd show at Fortitude '
                'Fitness Gym on Jan. 9.'
            ),
            'body': (
                'In June 2018, Austin Springer submitted Giga Chikadze in the third round on Dana White’s '
                'Contender Series. On Jan. 9, the Vancouver gym owner has a different role. His promotion, '
                'NorthWest Championship, is putting on its 32nd show at Fortitude Fitness Gym.'
                '\n\nSpringer owns Vancouver Elite MMA as well as the promotion. His gym bio describes a '
                'coaching résumé that runs from tumbling classes for three-year-olds to preparing professionals '
                'for title fights. He also works full-time for Clark-Cowlitz Fire & Rescue. His own fight '
                'record is the quickest way to introduce him, but the January show offers a look at what he’s '
                'built in Vancouver.'
                '\n\nThe gym hosted NorthWest Championship 31 in November and will open its doors again for a '
                'card that includes MMA, tag-team jiu-jitsu, and combat jiu-jitsu. Individual matchups are '
                'still pending. For now, the story is the gym itself. For a night, the place where people come '
                'to learn how to fight is also the place where Vancouver can come watch them compete.'
            ),
        },
        'northwest-championship-32-vancouver-january-guide': {
            'published_at': '2026-12-09T21:22:22+00:00',
            'published_on': '2026-12-09',
            'type': 'Event guide',
            'title': 'NorthWest Championship 32 Brings MMA Back to Vancouver on Jan. 9',
            'summary': (
                'Fortitude Fitness Gym hosts an evening of MMA and jiu-jitsu on Jan. 9. '
                'Individual matchups are pending.'
            ),
            'body': (
                'NorthWest Championship 32 is scheduled for Saturday, Jan. 9, 2027, at '
                'Fortitude Fitness Gym in Vancouver. Vancouver Elite MMA lists doors at 5 '
                'p.m. Pacific and the first action at 6 p.m. The promoter has announced MMA, '
                'tag-team jiu-jitsu and combat jiu-jitsu for the evening. The individual '
                'matchups are pending.\n\n'
                'Fortitude Fitness also hosted NorthWest Championship 31 on Nov. 14. It’s '
                'home to Vancouver Elite MMA, whose owner and coach Austin Springer competed '
                'professionally in Bellator and the UFC. The January event brings competition '
                'back to the gym that hosts the series and gives Vancouver-area fans a local '
                'date on the winter MMA calendar.\n\n'
                'The promoter bills the show as family-friendly. With several disciplines on '
                'the same card, the final bout order will show where the MMA bouts fall in '
                'the evening.'
            ),
            'sources': [
                ['NorthWest Championship 32 event page',
                 'https://vancouverelitemma.net/event/northwest-championship-32/'],
                ['November’s NorthWest Championship 31 listing',
                 'https://vancouverelitemma.net/event/northwest-championship-31/'],
                ['Vancouver Elite MMA’s Austin Springer profile',
                 'https://vancouverelitemma.net/coach/austin-springer/'],
            ],
        },
    },
    'wa-wfc-200-ilani': {
        'mitch-reed-wayne-williams-wfc-200-muay-thai-title': {
            'published_at': '2026-12-17T04:58:04+00:00',
            'published_on': '2026-12-16',
            'type': 'Card preview',
            'title': 'The Other Belt at WFC 200 Belongs to Muay Thai',
            'summary': (
                'Portland’s Mitch Reed and Bellingham’s Wayne Williams meet for the amateur Muay Thai title at '
                '185 pounds in Ridgefield.'
            ),
            'body': (
                'The 300-pound bare-knuckle bout gets the headline at WFC 200. There’s another fight worth '
                'circling on Saturday’s card at ilani. Mitch Reed of Portland and Wayne Williams of Bellingham '
                'meet for the amateur Muay Thai title at 185 pounds.'
                '\n\nWilliams, who goes by “Batman Smoov,” has described a path from playing for the Bellingham '
                'Bulldogs semi-pro football team to competing for belts in kickboxing and Muay Thai. He says he '
                'began fighting in 2022. At ilani, the Bellingham fighter gets another title bout against an '
                'opponent coming up from Portland.'
                '\n\nWFC is marking its 200th show with several disciplines on the same card. We’ve already '
                'covered the bare-knuckle headliner and the amateur MMA title fight. Reed and Williams are the '
                'reason to make time for the Muay Thai bout, too.'
            ),
        },
        'garcia-gill-wfc-200-welterweight-title': {
            'published_at': '2026-12-09T21:22:22+00:00',
            'published_on': '2026-12-09',
            'type': 'Card update',
            'title': 'Updated WFC 200 Card Lists Jose Garcia Against Deondre Douglas',
            'summary': (
                'World Fighting Championships sent a revised Dec. 19 lineup with Douglas '
                'opposite Garcia at ilani.'
            ),
            'body': (
                'Updated Dec. 17. The latest WFC 200 graphic supplied by World Fighting '
                'Championships lists Deondre Douglas against Jose Garcia. The original '
                'preview covered Garcia’s earlier booking against Isaac Gill.\n\n'
                'Garcia stopped Timothy Collins 41 seconds into the second round at WFC 187. '
                'Gill, listed as Isaac Gil in fight records, submitted Nick Tarabochia in the '
                'first round on the same card. The Washougal High School graduate later '
                'submitted Wyatt Perkins at WFC 196 in August. That gives him two first-round '
                'submission wins on WFC cards this year.\n\n'
                'WFC 200 also includes bare-knuckle boxing and Muay Thai. The promoter lists doors at 6 '
                'p.m. Pacific and the first fight at 7 p.m. at the ilani Cowlitz Ballroom.'
            ),
            'sources': [
                ['WFC 200 official fight card',
                 'https://www.wfcfights.com/events/wfc-200-ilani'],
                ['WFC 187 results for both fighters',
                 'https://www.sherdog.com/events/WFC-World-Fighting-Championships-187-111433'],
                ['Gill’s amateur fight record',
                 'https://www.sherdog.com/fighter/Isaac-Gil-477851'],
                ['Washougal fighter profile',
                 'https://washington-mail.com/washougal-grad-isaac-gil-drawn-to-excessive-stakes-of-combined-martial-arts-combating/'],
            ],
        },
        'nelson-krider-wfc-200-ridgefield': {
            'published_at': '2026-12-09T21:22:22+00:00',
            'published_on': '2026-12-09',
            'type': 'Card preview',
            'title': 'Abraham Nelson Takes on Isaiah Krider in a WFC 200 Featherweight Bout',
            'summary': (
                'Nelson and Krider bring experience from Portland’s Roseland Theater to their '
                'Dec. 19 amateur featherweight bout.'
            ),
            'body': (
                'Abraham Nelson returns to ilani on Saturday, Dec. 19, to face Isaiah Krider '
                'at WFC 200. The promoter lists the matchup at 145 pounds on its amateur MMA '
                'card in Ridgefield.\n\n'
                'Nelson, listed as Abram Nelson in fight records, went all three rounds with '
                'David Stevens at WFC 187 in March and lost a unanimous decision. He followed '
                'that with a second-round submission of Angel Urena at Rumble at the Roseland '
                '134 in August. Krider has an amateur win over Christopher Smith on an '
                'ExciteFight card. He also fought at the Roseland, where Noe Angel-Ortiz '
                'stopped him in the second round in December 2025.\n\n'
                'Both fighters have competed at Portland’s Roseland Theater. Their Ridgefield '
                'matchup shares the bill with an amateur welterweight title fight between '
                'Jose Garcia and Isaac Gill. WFC lists the first fight at 7 p.m. Pacific.'
            ),
            'sources': [
                ['WFC 200 official fight card',
                 'https://www.wfcfights.com/events/wfc-200-ilani'],
                ['WFC 187 results',
                 'https://www.sherdog.com/events/WFC-World-Fighting-Championships-187-111433'],
                ['Nelson’s August result',
                 'https://allcombats.com/fighter/abram-nelson'],
                ['Krider’s amateur fight record',
                 'https://www.sherdog.com/fighter/Isaiah-Krider-483952'],
            ],
        },
        'jennett-banks-wfc-200-ridgefield': {
            'published_at': '2026-12-08T23:16:41+00:00',
            'published_on': '2026-12-08',
            'type': 'Card preview',
            'title': 'Jimmy Jennett Meets Steve Banks in the WFC 200 Bare-Knuckle Main Event',
            'summary': (
                'Two fighters with bare-knuckle experience meet in an advertised '
                '300-pound bout at ilani in Ridgefield on Dec. 19.'
            ),
            'body': (
                'Jimmy Jennett fought Tony Lopez on a BKFC card in Mississippi in '
                '2018, after a run through regional MMA that included stoppage wins '
                'over Scot Davenport and Derek Luna Harris. World Fighting Championships '
                'has booked him against Steve “Panda” Banks on Dec. 19 in Ridgefield.\n\n'
                'Banks has the more recent bare-knuckle result of the two. At '
                'KnuckleMania V in January 2025, he stopped Joey Dawejko in the '
                'third round in Philadelphia. The Pennsylvania commission records '
                'the result as a TKO. WFC advertises the Jennett matchup at 300 pounds.\n\n'
                'The card also includes two amateur title bouts. Jose Garcia meets '
                'Isaac Gill in MMA at 170 pounds, and Mitch Reed meets Wayne Williams '
                'in Muay Thai at 185. WFC lists the first fight at 7 p.m. Pacific at ilani.'
            ),
            'sources': [
                ['World Fighting Championships event and fight card',
                 'https://alligator-saxophone-f9t4.squarespace.com/events/wfc-200-ilani'],
                ['FightBook MMA main event listing',
                 'https://www.fightbookmma.com/events/wfc-200-jennett-vs-banks/'],
                ['BKFC record for Jennett', 'https://www.bkfc.com/fighters/jimmy-jennett'],
                ['Sherdog MMA fight history for Jennett', 'https://www.sherdog.com/fighter/Jimmy-Jennett-81669'],
                ['Pennsylvania commission KnuckleMania V results',
                 'https://www.pa.gov/content/dam/copapwp-pagov/en/dos/programs/state-athletics/results/2025/01-25-25%20results%20-%20bkfc%20-%20feldman%20-%20phila.%20pa.pdf#page=1'],
            ],
        },
    },
    'fl-probox-kissimmee-2026-12-12': {
        'conceicao-lucero-revised-kissimmee-card': {
            'published_at': '2026-12-10T22:25:45+00:00',
            'published_on': '2026-12-10',
            'type': 'Report',
            'title': 'Olympic Gold Medalist Hebert Conceição Meets Isaias Lucero on Revised Kissimmee Card',
            'summary': (
                'Ángel Daniel García now faces Frency Fortunato Saya after Luis Alberto López and '
                'Dominic Valle came off Saturday’s ProBox bill.'
            ),
            'body': (
                'Saturday’s ProBox card in Kissimmee now features two ten-round pairings with a '
                'reshuffled lineup. Olympic gold medalist Hebert Conceição is scheduled to face '
                'Isaias Lucero on Dec. 12, while Ángel Daniel García will meet Frency Fortunato '
                'Saya. Luis Alberto López and Dominic Valle were both part of the earlier lineup '
                'and have withdrawn.\n\n'
                'Conceição was behind after two rounds of the Tokyo Olympic middleweight final '
                'before stopping Oleksandr Khyzhniak in the third. He arrives in Kissimmee unbeaten '
                'in 12 professional fights, including an eighth-round knockout of José de Jesús '
                'Adame Chío in September. Lucero is listed at 20–4 and gives the Brazilian a '
                'professional opponent with twice as many recorded bouts.\n\n'
                'García and Saya had been preparing for different opponents on the same card. '
                'García was due to meet López, while Saya was matched with Valle. Their new pairing '
                'keeps both fighters on at Osceola Heritage Park, where the updated bill also lists '
                'Malachi Ross against Rashid Stevens.'
            ),
            'sources': [
                ['Report on the withdrawals and replacement pairings',
                 'https://worldboxingsuperseries.com/luis-alberto-lopez-dominic-valle-off-saturday-proboxtv-card/'],
                ['Updated BoxingScene lineup',
                 'https://www.boxingscene.com/events/hebert-conceicao-sousa-vs-isaias-lucero'],
                ['Conceição’s Olympic final',
                 'https://www.olympedia.org/results/19005748'],
                ['Conceição’s previous professional bout',
                 'https://boxerbook.com/bouts/210029/hebert-conceicao-vs-isaias-lucero'],
            ],
        },
        'lopez-garcia-kissimmee-preview': {
            'published_at': '2026-12-08T23:01:04+00:00',
            'published_on': '2026-12-08',
            'type': 'Card preview',
            'title': 'Kissimmee Preview Updated After López and Valle Withdraw',
            'summary': (
                'Ángel Daniel García will now face Frency Fortunato Saya on the Dec. 12 ProBox card.'
            ),
            'body': (
                'Update, Dec. 10: Luis Alberto López and Dominic Valle have withdrawn. '
                'Ángel Daniel García is now paired with Frency Fortunato Saya. The updated '
                'card also lists Hebert Conceição against Isaias Lucero.\n\n'
                '## Original preview, published Dec. 8\n\n'
                'Luis Alberto López showed in September how quickly a body attack can change '
                'a fight. He dropped Daniel Lugo in the second round in Oceanside and stopped '
                'him in the third. On Saturday, López makes his second appearance for ProBox '
                'against Ángel Daniel García at the Events Center at Osceola Heritage Park.\n\n'
                'López held the IBF title at 126 pounds and enters Kissimmee at 33–3. García, '
                'from Ensenada, is 20–2 with 16 knockouts. That finishing record is the reason '
                'to watch the early rounds closely. García has power of his own when López '
                'comes forward, and the bout is scheduled for ten rounds if both can take '
                'the other’s best shots.\n\n'
                'Dominic Valle also returns after a September win on the same Oceanside card. '
                'He and Francois Scarboro Jr. were both unbeaten going in, and Valle took a '
                'unanimous decision over ten rounds. Now 14–0, he is scheduled for another '
                'ten-round bout against Frency Fortunato Saya. ProBox lists a 6 p.m. Eastern '
                'start for the Kissimmee card.'
            ),
            'sources': [
                ['Updated Dec. 12 ProBox lineup',
                 'https://www.boxingscene.com/events/hebert-conceicao-sousa-vs-isaias-lucero'],
                ['ProBox TV fight card and event information',
                 'https://proboxtv.com/luis-venado-lopez-vs-angel-daniel-garcia-december-12-2026-en/'],
                ['The Ring report on López vs. Lugo',
                 'https://www.ringmagazine.com/news/luis-alberto-lopez-stops-daniel-lugo-in-three-rounds-5azdFXmW17ElCIhceouTO2'],
                ['BoxingScene fighter profile for García', 'https://www.boxingscene.com/fighters/angel-garcia'],
                ['BoxingScene result for Valle vs. Scarboro',
                 'https://www.boxingscene.com/fights/dominic-valle-vs-francois-scarboro'],
            ],
        },
    },
    'mn-ignite-fights-115': {
        'rodriguez-chapek-ignite-fights-115': {
            'published_at': '2026-12-08T23:59:21+00:00',
            'published_on': '2026-12-08',
            'type': 'Card preview',
            'title': 'Ricky Rodriguez Welcomes Unbeaten Thomas Chapek to Ignite Fights',
            'summary': (
                'Chapek comes into his Ignite debut at 3–0. Rodriguez is back on the Shakopee '
                'card Dec. 12.'
            ),
            'body': (
                'Thomas Chapek earned his third amateur MMA win in September at 3 River '
                'Throwdown 27. His first-round submission of Edward Montes kept him unbeaten '
                'and set up his Ignite Fights debut. On Saturday, Dec. 12, the promotion has '
                'him facing Ricky Rodriguez in a featherweight bout at Canterbury Park Expo '
                'Center in Shakopee.\n\n'
                'Greyball lists Rodriguez at 2–1 and credits Chapek with three submission '
                'wins. Rodriguez has prior experience at Ignite, while Chapek comes from '
                'Chippewa Falls, Wisconsin, for the promotion’s three-round featherweight '
                'matchup.\n\n'
                'The matchup is part of Ignite Fights 115, a mixed MMA and Muay Thai card '
                'headlined by Joshua Fleck and Jeremiah Huff. The ticket listing puts doors at '
                '1 p.m. Central and the start at 1:30 p.m.'
            ),
            'sources': [
                ['Combat Registry Ignite Fights 115 lineup',
                 'https://combatreg.com/events/IGNITE-FIGHTS-115:6f12a152-24d1-4851-a9f6-0d5002ec8465'],
                ['Ignite Fights announcements',
                 'https://www.findglocal.com/US/Shakopee/139187959493791/Ignite-Fights'],
                ['Chapek’s amateur record',
                 'https://greyball.com/fighters/thomas-chapek-307865?from=ignite-fights-115-70836'],
                ['Rodriguez’s amateur record',
                 'https://greyball.com/fighters/ricky-rodriguez-306793?from=ignite-fights-115-70836'],
                ['Ignite Fights 115 ticket listing',
                 'https://www.nitrotickets.com/event/1287/ignite-fights-115-1212'],
            ],
        },
        'fleck-huff-ignite-fights-115-shakopee': {
            'published_at': '2026-12-08T23:49:00+00:00',
            'published_on': '2026-12-08',
            'type': 'Card preview',
            'title': 'Joshua Fleck and Jeremiah Huff Headline Ignite Fights 115',
            'summary': (
                'Fleck returns to Canterbury Park after an August win there. '
                'Huff comes back to Minnesota after fighting on an LFA card in April.'
            ),
            'body': (
                'Joshua Fleck returns to Shakopee four months after edging Garrett '
                'Carlson by split decision at Ignite Fights 114. The promotion '
                'pairs Fleck with Jeremiah Huff on Saturday, Dec. 12, at the same '
                'Canterbury Park Expo Center. Combat Registry schedules their '
                'main event for three rounds.\n\n'
                'Huff opened his professional career with a split-decision win '
                'over Luis Guevara in September 2025. In April, he came to '
                'Minnesota for LFA 231 in Prior Lake, where Ralph Hernandez III '
                'stopped him late in the first round. Fleck has seven professional '
                'bouts on the registry’s card, while Huff enters after two.\n\n'
                'The lineup also includes a heavyweight matchup between Danyelle '
                'Williams and Derek Benoit. The ticket listing gives a 1 p.m. '
                'Central door time and a 1:30 p.m. start for the MMA and Muay Thai card.'
            ),
            'sources': [
                ['Combat Registry Ignite Fights 115 lineup',
                 'https://combatreg.com/events/IGNITE-FIGHTS-115:6f12a152-24d1-4851-a9f6-0d5002ec8465'],
                ['Ignite Fights 115 ticket listing', 'https://www.nitrotickets.com/event/1287/ignite-fights-115-1212'],
                ['Ignite Fights 114 results', 'https://www.nextknockout.com/events/ignite-fights-114-613507'],
                ['MMAStock fight history for Huff', 'https://mmastock.com/fighter/jeremiah-huff'],
                ['Sherdog LFA 231 results', 'https://www.sherdog.com/events/LFA-231-Lozej-vs-Ibarra-111871'],
            ],
        },
        'cadin-vowels-manny-hernandez-shakopee-preview': {
            'published_at': '2026-12-08T23:01:04+00:00',
            'published_on': '2026-12-08',
            'type': 'Card preview',
            'title': 'Cadin Vowels and Manny Hernandez Get Five Rounds at Ignite Fights 115',
            'summary': (
                'Vowels comes off a first-round knockout. Hernandez has already won by '
                'submission on an Ignite card. They meet at middleweight in Shakopee on Dec. 12.'
            ),
            'body': (
                'Cadin Vowels needed 2:08 to stop Kaden Moon at LFA 242 in September. On '
                'Saturday at Canterbury Park, he draws an amateur opponent with a history '
                'of quick finishes of his own. Combat Registry lists Vowels and Manny '
                'Hernandez for five rounds at middleweight.\n\n'
                'Hernandez already has a win under the Ignite banner. He submitted Tremaine '
                'Jackson in the first round at Mecca 24 in February 2025. His amateur record '
                'also includes a second-round submission of Nicholas Freeze on an Anthony '
                'Pettis FC card in Milwaukee. Those results give Vowels a different matchup '
                'from September. This time, a quick exchange on the feet could be only the '
                'start of the round.\n\n'
                'The Shakopee event includes MMA and Muay Thai. Combat Registry also lists '
                'Joshua Fleck against Jeremiah Huff in a three-round MMA bout at '
                'super welterweight. Minnesota’s Office of Combative Sports lists the event '
                'for 1 p.m. Central at Canterbury Park on Saturday.'
            ),
            'sources': [
                ['Minnesota Office of Combative Sports calendar',
                 'https://www.dli.mn.gov/our-areas-service/combative-sports/calendar-combative-sports-events'],
                ['Combat Registry bout card',
                 'https://combatreg.com/events/IGNITE-FIGHTS-115:6f12a152-24d1-4851-a9f6-0d5002ec8465'],
                ['LFA 242 results for Vowels',
                 'https://www.lfa.com/bittencourt-delivers-knockout-in-lfa-242-main-event/'],
                ['Sherdog amateur fight history for Hernandez',
                 'https://www.sherdog.com/fighter/Manny-Hernandez-442973'],
            ],
        },
    },
    'ut-fierce-fc-55': {
        'talon-carvalho-three-opponents-fierce-55': {
            'published_at': '2026-12-11T21:23:00+00:00',
            'published_on': '2026-12-11',
            'scheduled': True,
            'type': 'Card preview',
            'title': 'Three Opponents in Three Weeks for Talon Carvalho at Fierce FC 55',
            'summary': (
                'Fierce FC promoter Zack Partridge explains how Victor Flores stepped in on fight week for'
                ' Carvalho’s second professional bout.'
            ),
            'body': (
                'Fierce FC promoter Zack Partridge told Hotdog Fighting that Victor Flores accepted the'
                ' fight against Talon Carvalho on Monday, becoming Carvalho’s third opponent in three'
                ' weeks. They’re scheduled to meet Saturday at the Salt Lake Masonic Temple.'
                '\n\nPartridge described Flores as a Brigham Young University student with amateur Muay Thai'
                ' experience. He said Carvalho was willing to fight through the opponent changes. By the'
                ' time Flores accepted, Carvalho had only a few days before his second professional bout.'
                '\n\nCarvalho won his pro debut at Fierce FC 52 in September, submitting Roberto Vela with a'
                ' rear-naked choke in the second round. Vela’s background was part of what made the result'
                ' stand out to Partridge, who described him as a decorated wrestler and a jiu-jitsu black'
                ' belt.'
                '\n\nPartridge said Carvalho is still relatively new to training and rarely takes time off. He'
                ' sees UFC potential in him. Saturday offers an early look at how Carvalho handles a'
                ' different part of the job, with his opponent settled only days before the fight.'
                '\n\n## How to watch'
                '\n\nFierce lists the first fight for Saturday, Dec. 12 at 4 p.m. Pacific / 5 p.m. Mountain.'
                ' Spectation Sports requires a paid account and lists auto-renewing subscriptions at $19.99'
                ' a month or $89.99 a year. Its event page displays Dec. 13.'
            ),
            'reader_links': [
                ['Fierce’s official schedule', 'https://www.fiercefightingchampionship.com/tickets-dec-12th-masonic-temple'],
                ['Spectation Sports event page', 'https://spectationsports.com/events/fierce-fc-55'],
                ['Monthly plan', 'https://spectationsports.com/create-account?type=monthly'],
                ['Annual plan', 'https://spectationsports.com/create-account?type=annual'],
                ['Fierce FC 52 result', 'https://fightrec.com/fighters/ro/roberto-vela.html'],
            ],
        },
        'zack-partridge-kent-mafileo-ufc-shot-fierce-55': {
            'published_at': '2026-12-11T21:20:00+00:00',
            'published_on': '2026-12-11',
            'scheduled': True,
            'type': 'Feature',
            'title': 'Why Zack Partridge Thinks Kent Mafileo Deserves a UFC Shot',
            'summary': (
                'Mafileo’s longtime cornerman explains how the Phillip Latu main event came together and'
                ' why he believes Mafileo can compete with UFC heavyweights.'
            ),
            'body': (
                'Fierce FC promoter Zack Partridge first connected with Phillip Latu in a locker room at'
                ' an LFA event. When it came time to book Kent Mafileo for the Fierce FC 55 main event,'
                ' Partridge wanted an experienced heavyweight he could count on to take the fight. He said'
                ' willing opponents have been hard to find.'
                '\n\nMafileo and Latu are scheduled to headline Saturday’s card at the Salt Lake Masonic'
                ' Temple. Latu, who is based in Colorado, has already fought in front of UFC'
                ' decision-makers. He faced Navajo Stirling on Dana White’s Contender Series in 2024, where'
                ' Stirling earned a contract with a second-round stoppage.'
                '\n\nPartridge has cornered Mafileo since his amateur days and considers him the face of'
                ' Fierce FC. In an interview with Hotdog Fighting, he pointed to the circumstances of two'
                ' losses when discussing Mafileo’s record. One came on short notice in the PFL. The other'
                ' came against a UFC veteran. Having watched Mafileo develop from the amateur ranks,'
                ' Partridge believes he can compete with UFC heavyweights.'
                '\n\n“Kent deserves a shot because he can go and make a lot of noise.”'
                '\n\nPartridge expects Mafileo to look for a finish on Saturday. In Latu, he’s booked him'
                ' against a fighter who has already had his own shot on the Contender Series. Now Mafileo'
                ' gets the main event in Salt Lake City to make his case.'
                '\n\n## How to watch'
                '\n\nFierce lists the first fight for Saturday, Dec. 12 at 4 p.m. Pacific / 5 p.m. Mountain.'
                ' Spectation Sports requires a paid account.'
            ),
            'reader_links': [
                ['Fierce’s official schedule', 'https://www.fiercefightingchampionship.com/tickets-dec-12th-masonic-temple'],
                ['Spectation Sports event page', 'https://spectationsports.com/events/fierce-fc-55'],
                ['Navajo Stirling’s UFC fight history', 'https://www.ufc.com/athlete/navajo-stirling'],
            ],
        },
        'how-fierce-fc-fills-a-room-in-utah': {
            'published_at': '2026-12-11T21:17:00+00:00',
            'published_on': '2026-12-11',
            'scheduled': True,
            'type': 'Feature',
            'title': 'How Fierce FC Fills a Room in Utah',
            'summary': (
                'Fierce FC promoter Zack Partridge explains how fighters bring in fans, why Idaho Falls'
                ' keeps drawing crowds, and what a local audience gets to see first.'
            ),
            'body': (
                'When Fierce FC promoter Zack Partridge talks about the competition for a Saturday night'
                ' in Utah, he brings up ski trips. He also brings up the free things a family can do'
                ' together. Those are some of the choices he thinks about when Fierce asks people to buy a'
                ' ticket.'
                '\n\nPartridge sees Utah as a hotbed for MMA talent. Filling a venue, he told Hotdog Fighting,'
                ' is its own challenge. Fighters help bring in the crowd. On the ticket page for Fierce FC'
                ' 55, fans can choose a fighter when they buy. Someone who comes to support one athlete can'
                ' end up watching a full card.'
                '\n\nIn his time running Fierce FC, Partridge has kept his small team busy. He said they put'
                ' on 12 to 13 cards a year, including a few trips to Idaho Falls, where fans have'
                ' consistently turned out.'
                '\n\nPartridge takes pride in consistently booking professionals on Fierce cards, and he wants'
                ' fans to pay attention to the amateurs coming through, too. At Saturday’s show at the Salt'
                ' Lake Masonic Temple, fans can see Kent Mafileo headline against Phillip Latu and Talon'
                ' Carvalho make his second professional appearance against Victor Flores.'
                '\n\nCarvalho was still an amateur when he fought on a Fierce card in 2023. The people who'
                ' came out to see him then have already had a few years to follow the same prospect'
                ' Partridge is asking fans to watch now.'
            ),
            'reader_links': [
                ['Fierce FC 55 ticket page', 'https://www.fiercefightingchampionship.com/tickets-dec-12th-masonic-temple'],
                ['Carvalho’s fight history', 'https://www.clinchteam.com/en/player/carvalho-talon-LCFjSVddr98r'],
            ],
        },
        'swain-pfeiffer-fierce-fc-55-salt-lake-city': {
            'published_at': '2026-12-08T23:59:21+00:00',
            'published_on': '2026-12-08',
            'type': 'Card preview',
            'title': 'Jett Swain and Michael Pfeiffer Get Five Rounds at Fierce FC 55',
            'summary': (
                'Two amateurs with experience on Fierce cards meet Dec. 12 at the Salt Lake '
                'Masonic Temple.'
            ),
            'body': (
                'Michael Pfeiffer already has a win on a Fierce Fighting Championship card, '
                'beating Santiago Izucar at Fierce FC 46. He meets Jett Swain on the Fierce FC '
                '55 on Saturday, Dec. 12, at the Salt Lake Masonic Temple. Combat Registry '
                'lists the bout for five rounds.\n\n'
                'Swain has also competed on Fierce’s amateur circuit. His recorded bout '
                'against Garrett Buckalew came at Fierce Challenger Series 18, where Buckalew '
                'took the win. The matchup puts two fighters already familiar with the '
                'promotion on the same card as heavyweight headliners Kent Mafileo and Phillip '
                'Latu.\n\n'
                'Fierce also advertises Brody Gourson against Masen Hansen. Doors at the '
                'Masonic Temple open at 4 p.m. Mountain, and the promotion lists the first '
                'fight for 5 p.m.'
            ),
            'sources': [
                ['Fierce FC 55 official lineup',
                 'https://www.fiercefightingchampionship.com/tickets-dec-12th-masonic-temple'],
                ['Combat Registry scheduled bouts',
                 'https://combatreg.com/events/Fierce-Fighting-Championship-55:a3ef0593-9238-4733-ba63-6f404c6baafe'],
                ['Sherdog’s Pfeiffer amateur fight history',
                 'https://www.sherdog.com/fighter/Michael-Pfeiffer-440265'],
                ['Sherdog’s Swain amateur fight history',
                 'https://www.sherdog.com/fighter/Jett-Swain-484909'],
                ['Fierce FC 55 bout order',
                 'https://next-fight.com/en/event/fierce-fc-55-fierce-fighting-championship-55'],
            ],
        },
        'kent-mafileo-phillip-latu-fierce-55-preview': {
            'published_at': '2026-12-08T23:01:04+00:00',
            'published_on': '2026-12-08',
            'type': 'Card preview',
            'title': 'Kent Mafileo and Phillip Latu Headline Fierce FC 55 in Salt Lake City',
            'summary': (
                'Mafileo has won three straight at Fierce. Latu moves back to heavyweight '
                'for their Dec. 12 main event at the Salt Lake Masonic Temple.'
            ),
            'body': (
                'Kent Mafileo’s September fight against Jarome Hatch ended in a way none of '
                'his previous professional wins had. The judges decided it. Mafileo won '
                'unanimously at Fierce FC 52 after stopping A.J. Perez and Reuben Roundstone '
                'in the first round in his previous two appearances. He returns to the '
                'Salt Lake Masonic Temple on Saturday to face Phillip Latu in a scheduled '
                'three-round heavyweight bout.\n\n'
                'Latu has already won at heavyweight in LFA, taking a unanimous decision '
                'over Joe Taylor in February 2025. His most recent outing was at light '
                'heavyweight, where Isaac Muluh beat him by unanimous decision at Fury FC '
                '124 in September. FightRec credits Latu with six stoppages in seven pro '
                'wins, so both men bring a record of ending fights early as well as a '
                'recent example of going the distance.\n\n'
                'Fierce also advertises Jett Swain against Michael Pfeiffer and Brody '
                'Gourson against Masen Hansen. Combat Registry lists both bouts for five '
                'rounds. The promotion lists doors at 4 p.m. and the first fight at 5 p.m. Mountain.'
            ),
            'sources': [
                ['Fierce Fighting Championship event listing',
                 'https://www.fiercefightingchampionship.com/tickets-dec-12th-masonic-temple'],
                ['Combat Registry bout card',
                 'https://www.combatreg.com/events/Fierce-Fighting-Championship-55:a3ef0593-9238-4733-ba63-6f404c6baafe'],
                ['Sherdog fight history for Mafileo', 'https://www.sherdog.com/fighter/Kent-Mafileo-224705'],
                ['FightRec fight history for Latu', 'https://fightrec.com/fighters/ph/phillip-latu.html'],
                ['RingCageMat bout history for Latu', 'https://www.ringcagemat.com/fighters/phillip-latu'],
            ],
        },
    },
    'nv-lfa-248': {
        'costa-ladd-two-new-champions-lfa-248': {
            'published_at': '2026-12-22T18:38:19+00:00',
            'published_on': '2026-12-22',
            'type': 'Event recap',
            'title': 'LFA Left Las Vegas With Two Very Different Champions',
            'summary': (
                'Davi Costa stopped Mason Hartshorn in the second. Shealor Ladd had to win a five-round '
                'decision for his belt.'
            ),
            'body': (
                'The Pearl Theater had two vacant belts to hand out at LFA 248. The first took 25 minutes '
                'to settle. The second was decided at 1:27 of Round 2.\n\n'
                'Shealor Ladd beat Wildemar Santos by unanimous decision for the light heavyweight title, '
                'with all three judges scoring it 49–46. Then Davi Costa stopped Mason Hartshorn with '
                'punches to win the flyweight championship. Costa had knocked out Devon Lozej in '
                'September. Now he has another stoppage and the belt he came to the Pearl to win.\n\n'
                'Ladd’s result is worth its own look. Vegas was his seventh pro fight. He earned the title '
                'shot by submitting Matt Adams in October, then went five rounds with Santos in December. '
                'A first defense against someone who can make him work that long again would tell us how '
                'much of that performance he can repeat as champion.\n\n'
                'Costa has a different question waiting. He’s already been on Dana White’s Contender '
                'Series, and he has put a run of wins together since that loss. Does LFA get him back for '
                'a defense, or does the wider flyweight market come calling first? That’s a year-end '
                'result with consequences for the promotion’s first few cards of 2027.'
            ),
        },
        'hernandez-mecate-lfa-248-las-vegas': {
            'published_at': '2026-12-08T23:59:21+00:00',
            'published_on': '2026-12-08',
            'type': 'Card preview',
            'title': 'Roberto Hernandez and Chris Mecate Meet on LFA’s Las Vegas Card',
            'summary': (
                'Both featherweights won on the scorecards in 2026. They meet Dec. 18 at the '
                'Pearl Theater.'
            ),
            'body': (
                'Chris Mecate headlined LFA 239 in August and left with a unanimous decision '
                'over Manuel Exposito. That card was in Ventura. His next LFA appearance takes '
                'him to the Pearl Theater at Palms Casino Resort in Las Vegas, where he faces '
                'Roberto Hernandez in a featherweight bout on Friday, Dec. 18.\n\n'
                'Hernandez edged Andrew Coyne by split decision at A1 Combat 34 in March. '
                'Sherdog records six decisions among his ten professional wins, including a '
                'unanimous decision over former UFC fighter Trevin Jones in Cage Warriors. The '
                'Las Vegas bout pairs two featherweights whose last recorded wins both went '
                'the full three rounds.\n\n'
                'LFA 248 also has vacant championships at flyweight and light heavyweight. The '
                'promotion lists the preliminaries at 4:30 p.m. Pacific and the main card at 6 '
                'p.m.'
            ),
            'sources': [
                ['Official LFA 248 card',
                 'https://www.lfa.com/two-titles-and-ufc-hall-of-famer-cub-swanson-at-lfa-248-in-las-vegas/'],
                ['Sherdog LFA 239 results',
                 'https://www.sherdog.com/events/LFA-239-Mecate-vs-Exposito-113687'],
                ['Sherdog’s Hernandez fight history',
                 'https://www.sherdog.com/fighter/Roberto-Hernandez-144519'],
            ],
        },
        'costa-hartshorn-two-vacant-titles-lfa-248': {
            'published_at': '2026-12-08T23:01:04+00:00',
            'published_on': '2026-12-08',
            'type': 'Card preview',
            'title': 'Davi Costa Fights for the Vacant LFA Flyweight Title in Las Vegas',
            'summary': (
                'Costa faces Mason Hartshorn at Palms on Dec. 18. Shealor Ladd and Wildemar '
                'Santos meet for the vacant light heavyweight belt on the same card.'
            ),
            'body': (
                'Davi Bittencourt Costa was fighting in Minnesota when he stopped Devon '
                'Lozej in the second round at LFA 242. His next fight is for a belt in '
                'the city he now calls home. Costa meets Mason Hartshorn for the vacant '
                'flyweight title at the Pearl Theater at Palms Casino Resort on Dec. 18.\n\n'
                'Hartshorn, 8–2, stopped Kelvin Martinez in 30 seconds at LFA 243. '
                'Costa’s finish came more than four minutes into the second round, '
                'when he caught Lozej with a head kick. Sherdog credits Costa with '
                'seven wins by knockout or TKO and seven by submission in a 17–4 career.\n\n'
                'Shealor Ladd and Wildemar Santos each won by submission at LFA 245. '
                'Ladd finished Matt Adams in the first round, and Santos submitted '
                'Sharaf Davlatmurodov in the third. Ladd has finished all five of his '
                'pro wins. Santos has ten submission victories. Their next fight '
                'decides the vacant light heavyweight championship.\n\n'
                'UFC veteran Themba Gorimbo is also booked against unbeaten Yusuf '
                'Esembaev at middleweight. LFA lists the main card for 6 p.m. Pacific.'
            ),
            'sources': [
                ['LFA 248 official card and start times',
                 'https://www.lfa.com/two-titles-and-ufc-hall-of-famer-cub-swanson-at-lfa-248-in-las-vegas/'],
                ['LFA 242 results for Costa',
                 'https://www.lfa.com/bittencourt-delivers-knockout-in-lfa-242-main-event/'],
                ['LFA 243 results for Hartshorn',
                 'https://www.lfa.com/maximov-earns-unanimous-decision-over-santos-in-lfa-243/'],
                ['Sherdog fight history for Costa', 'https://www.sherdog.com/fighter/Davi-Bittencourt-263121'],
                ['LFA 245 results for Ladd and Santos',
                 'https://www.lfa.com/khamzaev-submits-prescendo-to-claim-lfa-lightweight-world-title-at-lfa-245/'],
            ],
        },
    },
    'boxing-692278': {
        'war-in-the-bay-2-twelve-bout-card': {
            'published_at': '2026-12-10T22:50:32+00:00',
            'published_on': '2026-12-10',
            'type': 'Card preview',
            'title': 'Stone Boxing Caps Its San Jose Card at 12 Bouts',
            'summary': (
                'Stone Boxing invites Bay Area amateurs to compete on a compact Dec. 12 card in San '
                'Jose.'
            ),
            'body': (
                'Stone Boxing is calling for Bay Area amateurs for War In The Bay 2 on Saturday, '
                'Dec. 12, at its gym at 385 East Taylor Street in San Jose. The host has room for '
                'up to 12 bouts and names Rob Fernandez as the contact for submitting fighters.\n\n'
                'That gives the event the shape of a compact club card. A dozen is the cap, and the '
                'published listing leaves the individual pairings and running order open. It '
                'describes an evening show within a wider noon-to-10 p.m. event window. Fans '
                'planning around the opening bout should confirm the first bell with the host.\n\n'
                'For a spectator, the card offers a chance to follow amateur boxers at close range '
                'and see which names you’d come back to watch. Stone Boxing is already on the '
                'sanction calendar for War in Bay III in February, giving San Jose fans a second '
                'date to keep in mind.'
            ),
            'sources': [
                ['War In The Bay 2 sanction listing and contact',
                 'https://usaboxing.webpoint.us/wp15/Events2/ViewEvt-wp.php?EventID=692278'],
                ['War in Bay III sanction listing',
                 'https://usaboxing.webpoint.us/wp15/Events2/ViewEvt-wp.php?EventID=930662'],
            ],
        },
        'east-taylor-street-war-in-the-bay-2': {
            'published_at': '2026-12-10T22:50:32+00:00',
            'published_on': '2026-12-10',
            'type': 'Feature',
            'title': 'Stone Boxing Puts Its East Taylor Street Gym on the Bay Area Fight Calendar',
            'summary': (
                'Stone Boxing’s San Jose training room doubles as the venue for a USA '
                'Boxing-sanctioned show.'
            ),
            'body': (
                'At Stone Boxing, the gym’s regular Saturday schedule runs in the morning. On Dec. '
                '12, the same East Taylor Street address appears on the USA Boxing calendar for War '
                'In The Bay 2. A room where San Jose boxers take classes during the week will '
                'become the venue for a sanctioned club show.\n\n'
                'The gym runs classes for adults and younger athletes, with weekday hours starting '
                'before dawn. Its event notice invites boxers from around the Bay Area to submit '
                'their names. The card brings the wider amateur circuit into a room otherwise set '
                'aside for training.\n\n'
                'USA Boxing also lists a War In The Bay card at the same address in February 2026. '
                'Between that listing and Saturday’s show, the gym has put two dates on the '
                'calendar for local spectators to follow amateur boxing at East Taylor Street.'
            ),
            'sources': [
                ['Stone Boxing class schedule',
                 'https://www.stoneboxingsj.com/class-schedule'],
                ['Stone Boxing youth and adult programs',
                 'https://www.stoneboxingsj.com/pricing'],
                ['February sanction listing',
                 'https://usab.webpoint.us/wp15/Events2/ViewEvt-wp.php?EventID=692277'],
                ['December sanction listing',
                 'https://usaboxing.webpoint.us/wp15/Events2/ViewEvt-wp.php?EventID=692278'],
            ],
        },
        'the-name-on-the-door-at-stone-boxing': {
            'published_at': '2026-12-08T19:33:14+00:00',
            'published_on': '2026-12-08',
            'type': 'Feature',
            'title': 'The Name on the Door: Why Andy Vences Built Stone Boxing',
            'summary': (
                'Andy Vences fought 29 times as a pro. When he opened a gym in San Jose, he put his '
                'former manager’s name on the door. On Saturday, December 12, Stone Boxing is scheduled '
                'to host its first amateur show at the gym on East Taylor Street.'
            ),
            'body': (
                'Herb Stone met Vences at Third Street Gym while Vences was sparring with Jonathan '
                'Chicas, another fighter Stone would manage. Vences later signed with Stone and '
                'retired with a 23–5–1 record, including 12 knockouts. When it came time to name '
                'the gym, Vences told BoxingScene it was his trainer, Angel Cordon, who had first '
                'suggested honoring Stone. His wife reminded him of the idea.\n\n'
                'The gym was a team job right down to the ring. Vences told BoxingScene that parents '
                'from his fight team helped install the mats, hang the brackets and set up the ring. '
                'He planned space for regular classes and a separate area for the fighters preparing '
                'to compete. Now that room has a date on the USA Boxing calendar.\n\n'
                'Stone Boxing is calling the show War In The Bay 2 and capping it at 12 bouts. The '
                'public listing gives a noon-to-10 p.m. event window at 385 East Taylor Street, '
                'but it doesn’t list individual matchups or the first bell. Check with the host '
                'before heading over. If you go, tell us which boxer you’d come back to see. '
                'Someone on that card could be the reason you buy a ticket next time.'
            ),
            'sources': [
                ['USA Boxing event listing', 'https://usaboxing.webpoint.us/wp15/Events2/ViewEvt-wp.php?EventID=692278'],
                ['BoxingScene’s interview with Andy Vences',
                 'https://www.boxingscene.com/articles/andy-vences-launch-stone-boxing-memory-herb-stone-on-november-9'],
            ],
        },
    },
    'mma-559-fights-129-l1828': {
        'adrian-lee-knocks-out-antonio-vasquez-after-leaving-one': {
            'published_at': '2026-12-08T21:25:25+00:00',
            'type': 'Report',
            'published_on': '2026-12-08',
            'title': 'Adrian Lee Scores 31-Second Knockout at 559 Fights 129 After Leaving ONE',
            'summary': (
                'Adrian Lee knocked out Antonio Vasquez 31 seconds into the first round at '
                '559 Fights 129 on Dec. 6, days after publicly discussing his departure from '
                'ONE Championship and his goal of reaching the UFC.'
            ),
            'body': (
                'The lightweight bout at Eagle Mountain Casino in Porterville was Lee’s first '
                'professional fight outside ONE. Combat Registry lists him at 5–1 after the '
                'win, with all five victories coming inside the distance. It was also his first '
                'fight since a first-round TKO of Shozo Isojima in February.\n\n'
                'Lee made his professional debut with ONE in June 2024, joining the promotion '
                'where his older siblings Angela and Christian became champions. He won his '
                'first three fights by submission before Tye Ruotolo handed him his only loss '
                'in September 2025. The win over Isojima brought his ONE record to 4–1.\n\n'
                'In a Nov. 27 interview with Alonzo Hernandez, Lee credited ONE with giving him '
                'a platform and said the promotion had changed since he grew up watching his '
                'siblings compete there. He said he chose to test free agency because he wanted '
                'more experience and a busier schedule. His manager’s connections with 559 Fights '
                'helped land the Vasquez bout.\n\n'
                'Lee said he hoped to fight four or five times in 2027 and reach the UFC that year. '
                'He also discussed that goal with MMA Junkie before the fight. In Porterville, '
                'he got his first win since February and the quickest finish of his pro career.'
            ),
            'sources': [
                ['Combat Registry pro results',
                 'https://combatreg.com/events/559-Fights-129-Avalos-vs-Garcia:3c2db98f-3f66-43d6-9571-fb9c6e39d591'],
                ['ONE Championship fight history', 'https://www.onefc.com/athletes/adrian-lee/'],
                ['Alonzo Hernandez interview transcript',
                 'https://snap-summary.com/s/adrian-lee-on-leaving-one-championship-and-his-path-to-the-ufc-transcript'],
                ['MMA Junkie interview with Adrian Lee', 'https://www.youtube.com/watch?v=kpzF8NsYAkY'],
            ],
        },
        'seventeen-seconds-for-the-belt': {
            'published_at': '2026-12-07T14:56:00-08:00',
            'type': 'Event recap',
            'published_on': '2026-12-07',
            'title': 'Seventeen Seconds for the Belt at 559 Fights 129',
            'summary': (
                'If you went for a snack before the main event in Porterville, you might’ve missed '
                'the whole thing. Cruz Garcia Gonzalez knocked out Christian Avalos 17 seconds into '
                'the first round Sunday at Eagle Mountain Casino to take the 559 Fights lightweight title.'
            ),
            'body': (
                'Kyle Clark needed 75 seconds to stop Robert Barrios in their heavyweight title bout. '
                'Joshua Simpson had the longest night of those three title winners. He went all three '
                'rounds with Tony Cortez and took the featherweight bout by unanimous decision.\n\n'
                'The amateur fights had a different rhythm. Hanford’s Nathan Goodman edged Reedley’s '
                'Jacob Hernandez by split decision at 185 pounds. Visalia’s Lorenzo Quintana beat '
                'Fresno’s Joshiah Godinez by unanimous decision at 125. And Fresno’s Gavin Garcia '
                'took a unanimous decision over Madera’s Robert Baez at 135, bringing his CAMO record '
                'to 3–0. All three bouts went the full six minutes.\n\n'
                'CAMO lists Terry Robinson vs. Julian Medrano and Damien Iapichino vs. Julian Alvarado '
                'without results. Tapology lists both bouts as canceled.'
            ),
            'sources': [
                ['Combat Registry pro results',
                 'https://combatreg.com/events/559-Fights-129-Avalos-vs-Garcia:3c2db98f-3f66-43d6-9571-fb9c6e39d591'],
                ['CAMO amateur results', 'https://camomma.org/events/559-fights-129-l1828'],
                ['Tapology fight card and cancellations', 'https://www.tapology.com/fightcenter/events/149632-559-fights-129'],
            ],
        },
    },
    'mma-ssp-mma-l1919': {
        'dominik-king-first-win-over-tyson-harris-ssp-mma': {
            'published_at': '2026-12-13T18:39:04+00:00',
            'published_on': '2026-12-13',
            'type': 'Fight recap',
            'title': "Dominik King Gets His First Win Against a Fighter Who'd Already Won at SparStar",
            'summary': 'King earned a unanimous decision over Tyson Harris at 205 pounds in Commerce.',
            'body': (
                'Tyson Harris had already won a decision at SparStar. On Saturday in Commerce, Dominik King'
                ' got his first recorded amateur win the same way, taking a unanimous decision over Harris at'
                ' 205 pounds.'
                '\n\nWe went into the fight looking at what Harris would do in his second SparStar appearance'
                ' after winning his debut. King went all three rounds and got the vote from every judge. CAMO'
                " now lists King at 1-0 and Harris at 1-1. If SparStar brings King back, he'll be the one"
                ' coming in off a win.'
            ),
        },
        'gonzalez-club-title-ssp-mma-recap': {
            'published_at': '2026-12-13T17:33:04+00:00',
            'published_on': '2026-12-13',
            'type': 'Event recap',
            'title': 'Andrew Gonzalez Gets His Fourth Win and a Club Title in Commerce',
            'summary': 'Gonzalez stopped Eden Ibarra in the third round, and Dominik King took a unanimous decision over Tyson Harris at SSP MMA.',
            'body': (
                "Andrew Gonzalez went into Saturday's welterweight club title bout with three wins. He left The Compound by Dirt Dog with four after stopping Eden Ibarra in the third round at SSP MMA in Commerce. The official time was 2:00."
                '\n\nGonzalez was one of four club title winners on the card. Joseph Munoz submitted Lance Conway in the first round at 125 pounds. Kasandra Piccirilli took a split decision over Kimberly Padilla at 130 to move to 2-0, and Michael Martinez beat Shawnee Buss by unanimous decision at 145.'
                '\n\nAt light heavyweight, Dominik King gave Tyson Harris his first amateur loss. Harris had won his SparStar debut by decision. This time all three judges went with King, who came away with his first recorded amateur win.'
            ),
        },
        'harris-king-ssp-mma-commerce': {
            'published_at': '2026-12-10T22:50:32+00:00',
            'published_on': '2026-12-10',
            'type': 'Card preview',
            'title': 'Tyson Harris Takes on Dominik King After a Winning SSP Debut',
            'summary': (
                'Tyson Harris returns to SparStar after a decision win in his debut, with Dominik '
                'King opposite him at 205 pounds.'
            ),
            'body': (
                'Tyson Harris won his first recorded amateur bout on a SparStar card in Torrance in '
                'October. The Torrance fighter gets a second outing with the promotion on Saturday, '
                'Dec. 12, when he meets San Diego’s Dominik King at The Compound by Dirt Dog in '
                'Commerce. CAMO lists the light heavyweights for three two-minute rounds at 205 '
                'pounds.\n\n'
                'Harris went the full six minutes with Angel Luna in October and won a unanimous '
                'decision. Luna entered with a previous win on his record. King, listed at 0–0 by '
                'CAMO, gets an opponent who has already been through three rounds under the same '
                'format.\n\n'
                'CAMO puts Harris and King third on the published card, after a 185-pound bout '
                'between Lauritz David and Yervand Kachanyan. Fans heading to Commerce for the '
                'title bouts have a reason to arrive for the early part of the show. The scheduled '
                'start is 5 p.m. Pacific.'
            ),
            'sources': [
                ['Dec. 12 CAMO lineup',
                 'https://camomma.org/events/ssp-mma-l1919'],
                ['Harris’s October result',
                 'https://camomma.org/events/ssp-mma-l1928'],
            ],
        },
        'bonnell-gonzalez-ssp-mma-commerce': {
            'published_at': '2026-12-10T22:50:32+00:00',
            'published_on': '2026-12-10',
            'type': 'Card preview',
            'title': 'Joseph Bonnell Meets Eight-Bout Veteran Max Gonzalez in Commerce',
            'summary': (
                'Indio’s Joseph Bonnell takes on the more experienced Max Gonzalez in a three-round '
                'bantamweight bout.'
            ),
            'body': (
                'Joseph Bonnell’s first recorded amateur MMA fight lasted 47 seconds. The Indio '
                'bantamweight submitted Michael Garcia-Macadaan at Evolution Sports Expo in '
                'September. On Saturday, Dec. 12, he faces Victorville’s Max Gonzalez, who brings '
                'eight recorded amateur bouts to their 135-pound matchup at SSP MMA.\n\n'
                'CAMO lists Gonzalez at 5–3. He stopped Shawnee Buss in a featherweight bout in '
                'January, then fought Ethan Richardson at bantamweight in October and lost by '
                'second-round submission. Bonnell has one appearance on his CAMO record, but he has '
                'already won at the weight both men are booked to make in Commerce.\n\n'
                'CAMO schedules three three-minute rounds for the pair. Gonzalez has already been '
                'to the judges at 135, including in a 2025 bout against Ramiro Hernandez. A longer '
                'fight would give fans their first look at how Bonnell handles an extended amateur '
                'MMA bout.'
            ),
            'sources': [
                ['Official matchup and round length',
                 'https://camomma.org/events/ssp-mma-l1919'],
                ['Bonnell’s CAMO record',
                 'https://camomma.org/fighters/60f78ec8-0a8a-4832-8fe8-a11a073022b9'],
                ['Gonzalez’s CAMO record',
                 'https://camomma.org/fighters/5094d61f-3b13-46a3-9818-ec410967b3f1'],
            ],
        },
        'three-belts-and-two-unbeatens': {
            'published_at': '2026-12-07T14:50:54-08:00',
            'type': 'Card preview',
            'published_on': '2026-12-07',
            'title': 'Three Belts and Two Unbeatens at SSP MMA',
            'poll_pair': ['Tyler Tapia', 'Carlos Meza'],
            'summary': (
                'Three club titles are on the line Saturday in Commerce, but one of the best lines on '
                'the SSP MMA card comes without a belt attached. Tyler Tapia and Carlos Meza both '
                'come in at 2–0 in CAMO’s records. Six minutes of fight time, if they use it all, '
                'to see whose streak holds up.'
            ),
            'body': (
                'There are two 170-pound fights back to back on the posted lineup. The first is for '
                'a club title, with Walnut’s Andrew Gonzalez (3–0) facing Los Angeles’s Eden Ibarra '
                '(4–5). Ibarra has more recorded wins than Gonzalez has recorded fights. They get three '
                'three-minute rounds. Tapia and Meza follow at the same weight with two-minute rounds, '
                'so each trip back to the corner comes a little quicker.\n\n'
                'The first listed title fight is at 130 pounds. Kasandra Piccirilli of Desert Hot '
                'Springs brings a 1–0 record against Whittier’s Kimberly Padilla, who’s logged seven '
                'bouts in CAMO’s records. Later, Anaheim’s Michael Martinez (4–1) meets Simi Valley’s '
                'Shawnee Buss (3–4) for the 145-pound club title. That makes three belts across three '
                'weights, with four bouts in a row worth keeping your seat for.\n\n'
                'If you’re going, CAMO lists a 5 p.m. start on Saturday, December 12, at The Compound '
                'by Dirt Dog, 2909 Supply Avenue in Commerce. The posted lineup has 15 matchups. Check '
                'the official card before heading out in case the order or pairings change. As for '
                'that 2–0 versus 2–0 matchup, make your case on the event’s community board and come '
                'back after the bell to tell us what you saw.'
            ),
            'sources': [
                ['Official SSP MMA bout card and venue details', 'https://camomma.org/events/ssp-mma-l1919'],
            ],
        },
    },
    'boxing-930710': {
        'california-silver-gloves-weekend-guide': {
            'published_at': '2026-12-07T14:50:54-08:00',
            'type': 'Event guide',
            'published_on': '2026-12-07',
            'title': 'Your Weekend Guide to the California Silver Gloves',
            'summary': (
                'The California State Silver Gloves Championships run December 19 and 20 at The Rock '
                'Boxing Club in Carson. If you’re showing up to watch, circle noon on Saturday and '
                '1 p.m. on Sunday. Those are the boxing start times on USA Boxing’s official listing.'
            ),
            'body': (
                'The venue is at 415 West Torrance Boulevard. Saturday is the earlier start for '
                'spectators. On Sunday, the schedule also lists an officials’ clinic from 8 a.m. to '
                'noon, before boxing begins at 1 p.m. USA Boxing directs Sunday parking across the '
                'street.\n\n'
                'Weigh-ins are at 7 a.m. both days. The public schedule lists the start times for each '
                'session. Individual bout times and pairings aren’t listed there. If '
                'you’re going to cheer on someone from your gym, check with the host for their bout '
                'order and ask about admission before you leave. The official listing has a link to '
                'message the organizer.\n\n'
                'Coming with a crew? Share this guide so everyone has the right start time. After '
                'the session, drop a note on the event’s community board about the bout or gym that '
                'got you out of your seat.'
            ),
            'sources': [
                ['USA Boxing sanction, schedule and venue',
                 'https://usaboxing.webpoint.us/wp15/Events2/ViewEvt-wp.php?EventID=930710'],
            ],
        },
    },
    'battle-at-the-hive-5': {
        'john-parreira-combat-u-alpha-fit-thanksgiving': {
            'published_at': '2026-12-16T16:00:00+00:00',
            'published_on': '2026-12-16',
            'scheduled': True,
            'type': 'Feature',
            'title': 'John Parreira Trains at Combat U. He Still Comes Home for Rounds.',
            'summary': 'Carlos Becerra started training John Parreira at seven. He describes their Thanksgiving sessions at Alpha Fit and what it meant to see John win at Sacramento State.',
            'body': (
                'Over Thanksgiving, John Parreira went back to the Turlock gym where he learned to fight.'
                ' He had a bout coming up at Sacramento State, and Carlos Becerra wanted to get some rounds'
                ' in with him at Alpha Fit, the gym he calls his shop.'
                '\n\n“We didn’t have a Thanksgiving, bro. We trained all through Thanksgiving. We got sparring'
                ' rounds in over here at the shop, and it was enough to basically keep that edge, that'
                ' finisher’s edge.”'
                '\n\nParreira is coached by Combat U at Sacramento State. Becerra said it was John’s first'
                ' extended stretch training away from home, and he thanked Team Alpha Male for looking after'
                ' him. In the weeks before Battle at the Hive 5, Becerra said he was seeing John on Fridays.'
                ' He credits Sacramento State with making it possible for them to keep working together.'
                '\n\n“They opened up the facilities to us and, man, they’ve been really accommodating and'
                ' awesome. Can’t say enough about the whole program, bro.”'
                '\n\nWhen I called the first round against Daniel Stonefield competitive, Becerra jumped in.'
                ' “Actually, actually, dude, I’mma be honest with you, bro.” I’d watched Stonefield tie John'
                ' up and slow him down. Becerra wanted John to get some separation and said he yelled until'
                ' he lost his voice. In the second round, Parreira backed Stonefield to the fence and got'
                ' the stoppage at 0:45.'
                '\n\nWhen I asked what it felt like to see John win at Sacramento State, Becerra went back to a'
                ' conversation he’d had with the family years earlier.'
                '\n\n“I had told his parents and I had told him, you know, 10 years ago that this is where he'
                ' was going to be. I didn’t know exactly the scenarios and the circumstances that were going'
                ' to surround it.”'
                '\n\nBecerra started training Parreira at seven. He calls him his youngest pupil, his prodigy,'
                ' and a Maquina. That’s the name he gives his competition fighters at Alpha Fit. When I'
                ' asked about training through Thanksgiving, Becerra explained what he expects of anyone who'
                ' carries that name.'
                '\n\n“For a Maquina, discipline has to be part of your life. It can’t just come and go for six,'
                ' eight weeks, bro.”'
                '\n\nThe Thanksgiving rounds were one part of what Becerra recognized in John. He recognized'
                ' something else after the stoppage, when John took the mic and called out Andrew Beatty.'
                ' For Becerra, the confidence was familiar.'
                '\n\n“He’s just being on brand because that’s the way he was raised, you know? And I’m proud of'
                ' him, bro. I’m proud of him.”'
                '\n\nWhen I asked what he wanted for John next, Becerra went straight to a promise he’d made to'
                ' the family.'
                '\n\n“Right now, Sac State is the priority. … He’s studying to be a nurse. And that’s a promise'
                ' we made to his family, his mom, and everybody that that comes first, bro.”'
                '\n\nBecerra said he’d work with whatever Sacramento State had lined up for John. “Hit me up,'
                ' you know, when it’s time to kick some ass,” he said. “I’ll fly across this country. I’ll'
                ' fly across this world, bro.”'
            ),
        },
        'ryan-harwell-first-win-battle-at-the-hive-5': {
            'published_at': '2026-12-14T23:37:58+00:00',
            'published_on': '2026-12-14',
            'type': 'Fight recap',
            'title': 'Ryan Harwell Got His First Win in the First Fight of the Night',
            'summary': 'The Stockton bantamweight opened Battle at the Hive 5 with a unanimous decision over Jayden Allanach.',
            'body': (
                'Ryan Harwell had been to the third round in both of his amateur MMA fights. He went there'
                ' again Friday at Sacramento State. This time, all three judges picked him.'
                '\n\nHarwell beat Jayden Allanach by unanimous decision in the opening bout at Battle at the'
                " Hive 5. It was the Stockton bantamweight's first recorded amateur win and his first"
                " recorded fight in more than a year. He'd lost a decision to Austin Amberson in September"
                ' 2025 after getting stopped in the closing seconds of his debut that April.'
                "\n\nThe win came at 135 pounds, the same weight Harwell fought at against Amberson. What I'd"
                ' like to see next is a shorter turnaround. He waited 15 months between his last two'
                ' recorded fights. Now he has a win to build on and six more minutes of cage time to take'
                ' back to Ultimate Fitness.'
            ),
        },
        'niko-perez-jacob-davis-first-wins-battle-at-the-hive-5': {
            'published_at': '2026-12-14T23:37:58+00:00',
            'published_on': '2026-12-14',
            'type': 'Fight recap',
            'title': 'Two New Welterweights Put Their Names on the Card in Sacramento',
            'summary': 'Niko Perez stopped Viktor Oliver and Jacob Davis went the distance against Ty Crisp at Battle at the Hive 5.',
            'body': (
                'Niko Perez needed 1:46. Jacob Davis used all six minutes. The two welterweights fought'
                ' back-to-back Friday at Battle at the Hive 5, and both earned their first recorded amateur'
                ' MMA wins.'
                "\n\nPerez, out of San Jose, stopped Sacramento's Viktor Oliver in the first round. Davis, a"
                ' Sacramento fighter himself, followed him into the cage and took a unanimous decision over'
                ' Ty Crisp of Elk Grove. Both bouts were booked for three two-minute rounds at 170 pounds.'
                "\n\nJohn Parreira's win in the final bout gave the card its biggest welterweight story. Perez"
                ' and Davis gave the division two more names to remember. When Perez comes back, we may get'
                ' a look at what he does with a second round. Davis has already been through three, and'
                ' every judge liked what he did with them.'
            ),
        },
        'josiah-sandoval-wrestling-title-two-mma-wins-battle-at-the-hive-5': {
            'published_at': '2026-12-14T23:37:58+00:00',
            'published_on': '2026-12-14',
            'type': 'Fight recap',
            'title': 'A Year After His Wrestling Title, Josiah Sandoval Is 2-0 in MMA',
            'summary': 'The Sacramento City College state champion beat Jared Hunter by unanimous decision at the Hornets Nest.',
            'body': (
                'A year ago, Josiah Sandoval won a California community college wrestling title at 133'
                ' pounds for Sacramento City College. On Friday, he was back competing in Sacramento, this'
                ' time in a cage at 135. He beat Jared Hunter by unanimous decision at Battle at the Hive 5.'
                "\n\nSandoval's first amateur MMA win came in August, when he submitted Jesus Lares in the"
                ' second round. Against Hunter, he went the full three rounds for the first time. Hunter had'
                ' given the matchup some intrigue with a 47-second knockout in his previous fight. Friday'
                ' ended with every judge siding with Sandoval.'
                "\n\nThere's a good interview in those first two fights. Sandoval already knew what it took to"
                " win a wrestling tournament. Now he has a submission and a decision in MMA. I'd ask him"
                " what he felt comfortable doing against Hunter that he hadn't been ready to try in August."
                " His answer would tell us more about where he's going than the 2-0 alone."
            ),
        },
        'john-parreira-calls-out-andrew-beatty-battle-at-the-hive-5': {
            'published_at': '2026-12-13T15:39:48+00:00',
            'published_on': '2026-12-13',
            'type': 'Feature',
            'title': 'John Parreira Wants the Fight That Fell Through; He’s Calling Out Andrew Beatty',
            'summary': (
                'Parreira improved to 3–0 at Battle at the Hive 5, then called out the man he says he was'
                ' originally booked to fight.'
            ),
            'body': (
                'Daniel Stonefield found a way to slow John Parreira down. He tied him up. Parreira came'
                ' out fast at Battle at the Hive 5, but Stonefield weathered the opening rush and made the'
                ' first round competitive. Even when Parreira held him against the cage, Stonefield kept'
                ' him from getting back to the flurries he’d opened with. The broadcast crew picked up on'
                ' how well Parreira used his head position to keep Stonefield there.'
                '\n\nStonefield appeared to land a kick early in the second. Parreira came forward again,'
                ' backed him to the fence and let his hands go. This time, Stonefield stayed pinned as'
                ' Parreira threw hooks and straight punches in succession. The fight was stopped 45'
                ' seconds into the round. Parreira was 3–0, and he had a name on his mind: Andrew Beatty.'
                '\n\nParreira and Beatty had already won on the same night at Sacramento State. In May,'
                ' Parreira knocked out Bakhtyar Ahmadzai in eight seconds, while Beatty went all three'
                ' rounds and won a split decision. Parreira followed that with a 26-second submission of'
                ' Richard Nguyen in August. Stonefield made him work longer than either man had.'
                '\n\nAn early preview listed Beatty as Parreira’s opponent for the December card. After'
                ' beating Stonefield, Parreira said Beatty had pulled out because of his weight after'
                ' Thanksgiving. Parreira’s callout put the matchup back in the conversation. Now the'
                ' question is whether Beatty wants it, too.'
            ),
        },
        'john-parreira-stays-unbeaten-battle-at-the-hive-5': {
            'published_at': '2026-12-12T07:15:55+00:00',
            'published_on': '2026-12-11',
            'type': 'Event recap',
            'title': 'John Parreira Needed a Second Round. He Only Used 45 Seconds of It.',
            'summary': (
                'The Turlock amateur stopped Daniel Stonefield in the final bout at Battle at the Hive 5'
                ' in Sacramento. CAMO now lists him at 3–0.'
            ),
            'body': (
                'Eight seconds in May. Twenty-six in August. On Friday night at Sacramento State, John'
                ' Parreira finally heard the bell for a second round. He needed just 45 seconds of it to'
                ' stop Daniel Stonefield.'
                '\n\nCAMO recorded a second-round TKO at 0:45 in the final bout of Battle at the Hive 5, a'
                ' 170-pound matchup at the Hornets Nest. The win moved the Turlock amateur to 3–0. All'
                ' three of those wins have come inside the distance.'
                '\n\nParreira knocked out Bakhtyar Ahmadzai in eight seconds in May and submitted Richard'
                ' Nguyen in 26 seconds in August. That made Friday’s opening round longer than his first'
                ' two wins combined. Stonefield came in with two TKO wins on his CAMO record and gave'
                ' Parreira his first trip past the opening round.'
                '\n\nThree opponents, three finishes. The one who took Parreira furthest still had more than'
                ' two minutes left in the second round when the fight ended.'
            ),
            'reader_links': [
                ['Official CAMO results',
                 'https://camomma.org/events/fxc-battle-at-the-hive-4-muq40uhr'],
                ['Parreira’s CAMO fight history',
                 'https://camomma.org/fighters/07f512e7-241f-4e6d-b4cc-761f9ba750d0'],
            ],
        },
        'battle-at-the-hive-5-results-scharf-phillips-stepanyan': {
            'published_at': '2026-12-12T07:15:55+00:00',
            'published_on': '2026-12-11',
            'type': 'Event recap',
            'title': 'Five TKOs and a Split Decision at Battle at the Hive 5',
            'summary': (
                'Colin Phillips and Preston Scharf finished in under 40 seconds, Hakob Stepanyan edged'
                ' Logan Dias, and Josiah Sandoval stayed unbeaten on the Sacramento card.'
            ),
            'body': (
                'The fastest two finishes at Battle at the Hive 5 were four seconds apart. Colin Phillips'
                ' stopped Adrian Gonzalez Madrigal at 0:35 of Round 1 at the Hornets Nest. Two bouts'
                ' earlier, Preston Scharf stopped Ciaran Kemptner at 0:39. They accounted for two of the'
                ' five TKOs CAMO recorded on the Dec. 11 card at Sacramento State.'
                '\n\nMichael Peretti beat Carson Lutz by TKO at 1:21 of Round 1, and Niko Perez stopped'
                ' Viktor Oliver at 1:46 of the first. John Parreira supplied the fifth stoppage in the'
                ' final bout, beating Daniel Stonefield by TKO at 0:45 of Round 2.'
                '\n\nThe closest scorecard result came at 135 pounds. Hakob Stepanyan beat Logan Dias by'
                ' split decision after three three-minute rounds. In the next bout, Sacramento’s Josiah'
                ' Sandoval beat Jared Hunter by unanimous decision. CAMO lists Sandoval at 2–0.'
                '\n\nThree more bouts ended in unanimous decisions. Ryan Harwell defeated Jayden Allanach,'
                ' Andre Huddleston defeated Ali Hashimi, and Jacob Davis defeated Ty Crisp. All three went'
                ' to 2:00 of Round 3.'
            ),
            'reader_links': [
                ['Official CAMO results',
                 'https://camomma.org/events/fxc-battle-at-the-hive-4-muq40uhr'],
                ['All 10 results on Hotdog Fighting',
                 'https://hotdogfighting.com/regional/events/battle-at-the-hive-5#bout-card-heading'],
            ],
        },
        'stepanyan-dias-battle-at-the-hive-5': {
            'published_at': '2026-12-10T22:50:32+00:00',
            'published_on': '2026-12-10',
            'type': 'Card preview',
            'title': 'Hakob Stepanyan Returns to the Hornets Nest Against Logan Dias',
            'summary': (
                'The Rancho Cordova bantamweight returns to Sacramento State to face San Bruno’s '
                'Logan Dias.'
            ),
            'body': (
                'Hakob Stepanyan picked up his second amateur win at Sacramento State in May. On '
                'Friday, Dec. 11, the Rancho Cordova bantamweight returns to the Hornets Nest to '
                'face San Bruno’s Logan Dias at Battle at the Hive 5. CAMO lists them for three '
                'three-minute rounds at 135 pounds.\n\n'
                'Stepanyan submitted Luis Morales in the second round on that May card. He had '
                'already stopped Luay El Asad in February, then went the distance for the first '
                'time in a decision loss to Arsir Vargas in August. Dias’s August went the other '
                'way. He won a unanimous decision over Oliver Bonilla at 559 Fights 126 after '
                'losing by submission to Nathan Chastain earlier in the year.\n\n'
                'Dias teaches both jiu-jitsu and Muay Thai at 10th Planet Daly City. His win over '
                'Bonilla gives him a full three-round performance to build on, while Stepanyan gets '
                'another chance to show how he has developed since his first trip to the '
                'scorecards. CAMO lists the event start for 6 p.m. Pacific.'
            ),
            'sources': [
                ['CAMO bout card',
                 'https://camomma.org/events/fxc-battle-at-the-hive-4-muq40uhr'],
                ['Stepanyan’s CAMO record',
                 'https://camomma.org/Users-view%26id%3D23285'],
                ['Dias’s CAMO record',
                 'https://camomma.org/fighters/84623e78-a291-441f-9478-40df883d3fdf'],
                ['10th Planet Daly City instructors',
                 'https://10pdc.com/instructors'],
            ],
        },
        'sandoval-hunter-battle-at-the-hive-5': {
            'published_at': '2026-12-10T22:50:32+00:00',
            'published_on': '2026-12-10',
            'type': 'Card preview',
            'title': 'Josiah Sandoval and Jared Hunter Bring August Wins to Sac State',
            'summary': (
                'A California community college wrestling champion meets a San Francisco '
                'bantamweight coming off a 47-second knockout.'
            ),
            'body': (
                'Josiah Sandoval and Jared Hunter came out of their last amateur bouts with '
                'stoppage wins six days apart. They meet at 135 pounds on Friday, Dec. 11, at '
                'Battle at the Hive 5 in Sacramento, where Sandoval wrestled for Sacramento City '
                'College.\n\n'
                'Sandoval won California’s 2025 community college wrestling title at 133 pounds by '
                'pinning Victor Valley’s Paulo Valdez in the final. In his first recorded MMA bout, '
                'he submitted Jesus Lares in the second round on an A1 Combat card in August. Six '
                'days earlier, Hunter knocked out Liebekind Zinsmann in 47 seconds at a Zhong Luo '
                'Cage Fighting Series event. CAMO lists Sandoval with Team Alpha Male and Hunter '
                'with San Francisco’s El Niño Training Center.\n\n'
                'The two meet over three scheduled two-minute rounds. The booking puts a Sacramento '
                'wrestler who won his MMA debut in with an opponent who has already fought twice '
                'and found a quick finish in his latest outing. It’s one of three bantamweight '
                'pairings on the published card.'
            ),
            'sources': [
                ['CAMO bout card',
                 'https://camomma.org/events/fxc-battle-at-the-hive-4-muq40uhr'],
                ['3C2A state championship results',
                 'https://cccaastats.org/sports/wrest/2025-26/releases/202512144wsrzr'],
                ['Sandoval’s CAMO record',
                 'https://camomma.org/fighters/0f13fbbf-bd51-44ec-8622-ce93414c7b18'],
                ['Hunter’s CAMO record',
                 'https://camomma.org/fighters/964299e6-fca3-4edf-a4ed-ac3df4560b71'],
            ],
        },
        'thirty-four-seconds-and-a-belt-on-the-line-at-battle-at-the-hive-5': {
            'published_at': '2026-12-06T09:58:36-08:00',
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
            'published_at': '2026-12-03T12:48:29-08:00',
            'type': 'Card preview',
            'published_on': '2026-12-03',
            'title': 'A First-Time Fan’s Guide to Battle at the Hive 5',
            'summary': 'The Sacramento State card opens with Jayden Allanach vs. Ryan Harwell at 135 lb. It has ten listed matchups, with five different listed bout weights.',
            'body': 'Start with the bout list to find the matchups you want to follow. CAMO’s official card also lists round lengths and links to available fighter profiles.',
        },
    },
    'mma-unf-37-mv5sus8m': {
        'diego-sanchez-state-title-unf-37-farnsworth': {
            'published_at': '2026-12-22T18:38:19+00:00',
            'published_on': '2026-12-22',
            'type': 'Event recap',
            'title': 'Diego Sanchez Took the Belt With Two Seconds Left in the Round',
            'summary': (
                'Farnsworth moved up to meet Sanchez at 170. The new California champion left Burbank with '
                'his eighth amateur win.'
            ),
            'body': (
                'Brendan Farnsworth had already pictured the conversation after UNF 37. When Hotdog '
                'Fighting asked about a second interview, he told us to get together after he got the win. '
                'By the time they left Burbank, there was a more interesting question for Diego Sanchez. '
                'What did he want to do with the belt he had just won?\n\n'
                'Sanchez stopped Farnsworth by TKO at 2:58 of the opening round at the Burbank Marriott on '
                'Dec. 19. Two seconds before the horn, the California amateur welterweight title fight was '
                'over. CAMO now lists Sanchez at 8–1 and Farnsworth at 6–2.\n\n'
                'One detail from the interview still matters after the result. Farnsworth usually fights '
                'at 155. He took the fight at 170 and told us Sanchez was among the most complete '
                'opponents he had faced. His next booking will tell us whether he sees welterweight as a '
                'division he wants to explore or as a chance he took for this particular fight.\n\n'
                'At 170, the next question belongs to Sanchez. A defense would tell us what a challenger '
                'has to bring to take that belt from him. A move to the pros would open the division back '
                'up. Either way, UNF has a welterweight story to pick up the next time it books a card.'
            ),
        },
        'nurlan-kismetollayev-first-round-knockout-unf-37': {
            'published_at': '2026-12-22T18:38:19+00:00',
            'published_on': '2026-12-22',
            'type': 'Event recap',
            'title': 'Nurlan Kismetollayev Still Hasn’t Needed a Second Round',
            'summary': (
                'The Black House middleweight moved to 3–0 with an 84-second knockout of Brayan Ramirez in '
                'Burbank.'
            ),
            'body': (
                'Brayan Ramirez talked to Hotdog Fighting about patience before UNF 37. He had won two '
                'amateur fights by decision and could point to the times waiting for an opening had paid '
                'off. The fight with Nurlan Kismetollayev ended before either corner had a chance to send '
                'its fighter back out.\n\n'
                'Kismetollayev knocked out Ramirez at 1:24 of the first round on Dec. 19, winning the '
                '185-pound club title. He came in with two first-round TKO wins. An unbeaten opponent with '
                'two decision wins on his record gave this booking a different look on paper. The result '
                'made it three fights and three opening-round finishes for Kismetollayev.\n\n'
                'The next matchup has a hook built into it. Give Kismetollayev someone who has gone deep '
                'in title fights and we might finally see what changes for him between rounds. Put another '
                'quick starter across from him and neither fighter may get that far. Either matchup is '
                'easy to sell after what happened in Burbank.\n\n'
                'Ramirez told us before the fight he was interested in moving down a weight class '
                'eventually. His first loss gives that decision more weight. He can look for another shot '
                'at 185 or bring the same wrestling and patience to a smaller division. Kismetollayev will '
                'be there at the top of the middleweight conversation if he stays.'
            ),
        },
        'at-20-jovani-castaneda-california-title-unf-37': {
            'published_at': '2026-12-15T16:52:11+00:00',
            'published_on': '2026-12-15',
            'type': 'Interview',
            'title': 'At 20, Jovani Castaneda Is Fighting for a California Title',
            'summary': 'The Temecula flyweight went looking for the hardest sport he could find. Four years later, he heads to UNF 37 at 5–0.',
            'body': (
                'On a card with several of his teammates, Jovani Castaneda was the first one up. When'
                ' Hotdog Fighting asked how it felt to go before the rest of the team, he didn’t have to'
                ' think about it.'
                '\n\n“I love that shit.”'
                '\n\nAt 20, Castaneda says he has the most fights among the young fighters he trains with at'
                ' Dan Henderson’s gym in Temecula. He takes that role seriously, even if he doesn’t put a'
                ' title on it.'
                "\n\n“I wouldn't call myself the leader but a lot of the people there know me.”"
                '\n\nCastaneda was born and raised in Temecula and grew up playing soccer. At 16, he wanted to'
                ' try something different. “I was looking for the most difficult sport,” he said. He found a'
                ' gym nearby, took one trial class and “fell in love.” Four years later, he’s proud to'
                ' represent his hometown when he faces Eduard Zohrabyan for the California amateur flyweight'
                ' title at UNF 37 on Dec. 19 at the Burbank Marriott.'
                '\n\nAll five of Castaneda’s wins have come by unanimous decision, and conditioning has been'
                ' one of his main priorities this camp. He’s been using a VersaClimber for full-body'
                ' workouts to build the gas tank he’ll count on if the title fight goes all three rounds.'
                ' Away from the gym, he likes spending time outdoors to recharge.'
                '\n\nZohrabyan is 4–0 with three stoppage wins. Castaneda sees a confident boxer who “likes to'
                ' scrap.” He says he likes to scrap, too. As for what it means to have two unbeaten fighters'
                ' in the cage, Castaneda put it simply: “Either I could lose or he could lose, the record is'
                " cool but it's not everything.”"
                '\n\n“This is definitely going to be the toughest fight at this point in my career.”'
            ),
            'paragraph_links': {
                '4': ('UNF 37', 'https://hotdogfighting.com/regional/events/mma-unf-37-mv5sus8m'),
                '5': ('All five of Castaneda’s wins', 'https://camomma.org/fighters/30523f07-7b0c-47e0-907e-da1dbe93b3d4'),
                '6': ('Zohrabyan', 'https://camomma.org/fighters/dfb012d0-4370-4449-9e23-9cda459b81aa'),
            },
        },
        'brayan-ramirez-bringing-patience-unf-37-title-fight': {
            'matchup_pairs': [('Brayan Ramirez', 'Nurlan Kismetollayev')],
            'published_at': '2026-12-15T02:16:00+00:00',
            'published_on': '2026-12-14',
            'scheduled': True,
            'type': 'Interview',
            'title': 'Brayan Ramirez Is Bringing Patience to His UNF 37 Title Fight',
            'summary': (
                'The undefeated middleweight talks about his wrestling roots, what he learned '
                'from going the distance, and where he wants to go after UNF 37.'
            ),
            'body': (
                'Brayan Ramirez needed just 38 seconds to win his amateur MMA debut. But when he '
                'talked to Hotdog Fighting about his path to a title shot, he pointed to a lesson '
                'from the two fights that went the distance: patience.'
                '\n\nRamirez said he stayed patient in his decision wins over Blake Bernard and Kevin '
                'Qose. Against Qose, he said that patience paid off when he got the takedown. '
                'Wrestling is part of his background, and he still watches NCAA matches to learn '
                'from them. Ramirez’s CAMO fight record'
                '\n\nNow 3–0, Ramirez will face Nurlan “Crazy Horse” Kismetollayev for the Rising Stars '
                'middleweight title at UNF 37 on Saturday, Dec. 19, at the Burbank Marriott. '
                'Ramirez said it feels good to be undefeated because the record reflects his work '
                'in the gym. He’s proud of it, but he’s trying not to let it go to his head. He sees '
                'the title fight as a chance to show what he can do.'
                '\n\nKismetollayev is 2–0, with both wins coming by first-round TKO. When asked whether '
                'those quick finishes had factored into his preparation, Ramirez said he’d watched '
                'footage of both fights. Ramirez gave his take on Kismetollayev’s previous opponents.'
                '\n\n“No disrespect to them, but I feel like my striking is better than theirs.”'
                '\n\nAll three of Ramirez’s wins have asked something different of him. He’s won in under '
                'a minute, gone three two-minute rounds with Bernard, and gone three three-minute '
                'rounds with Qose. The title bout is set for three two-minute rounds. If it reaches '
                'the second, it’ll be the first time Kismetollayev has had to come out for another '
                'round in a CAMO bout. For Ramirez, it’ll be familiar ground.'
                '\n\nRamirez said he only needed to cut about five pounds to get to 185 and hasn’t felt '
                'drained by the cut. He’s eager to move down a weight class eventually, but he’s '
                'taking things one fight at a time.'
                '\n\nHis long-term goal is to fight in the UFC. Ramirez knows there’s a long road '
                'between an amateur title shot and that goal. For now, the fight in front of him '
                'is Kismetollayev on Saturday.'
            ),
            'paragraph_links': {
                '1': ('Ramirez’s CAMO fight record', 'https://camomma.org/fighters/463a247e-af98-4d94-b005-be98acd54326'),
                '2': ('UNF 37', 'https://hotdogfighting.com/regional/events/mma-unf-37-mv5sus8m'),
                '3': ('Kismetollayev', 'https://camomma.org/fighters/6ef5b0e9-dc8e-4aba-b5af-5168a635dd9b'),
            },
        },
        'five-us-fights-only-tell-part-of-rafayel-ktikyans-story': {
            'published_at': '2026-12-16T20:22:58+00:00',
            'published_on': '2026-12-16',
            'type': 'Interview',
            'title': 'Five U.S. Fights Only Tell Part of Rafayel Ktikyan’s Story',
            'summary': (
                'The Armenian amateur used to fight three times in a day. He believes those tournament '
                'rounds give him an edge against Colin Lauterbach at UNF 37.'
            ),
            'body': (
                'Rafayel Ktikyan remembers how quickly he had to put one fight behind him on tournament days. '
                'When Hotdog Fighting asked how the amateur scene overseas compared with California’s, he brought '
                'up the way boxers and wrestlers can compete several times in a day. He’d done the same in MMA.'
                '\n\n“Yeah, we will fight like three times in one day. Yeah, it’s like amateur fights there is '
                'good, because you’re like getting ready for pros. So you fight in bigger shows, like more people '
                'come to watch, you know, media stuff, all that.”'
                '\n\nKtikyan moved from Armenia to the U.S. at 18. He was about to turn 22 when he spoke with '
                'Hotdog Fighting and had fought five times here. His 165-pound catchweight bout against Colin '
                'Lauterbach at UNF 37 on Saturday, Dec. 19, in Burbank will be his sixth. Off that record are the '
                'bouts he says he fought in Armenia, Abu Dhabi, and Spain. Those are part of the reason he sees '
                'himself as the more experienced fighter on Saturday.'
                '\n\nKtikyan knows Lauterbach has been training a long time and has had his share of amateur '
                'fights. When Hotdog Fighting asked what he’d learned from his own experience, Ktikyan went '
                'straight to preparation. A tournament can make you put one fight behind you while you’re still '
                'getting ready for the next. For Burbank, he’s had time to consider one opponent, and he thinks '
                'what Lauterbach has seen of him in the U.S. mostly shows his wrestling. He’d welcome a chance to '
                'show more of the striking he works on at KD MMA.'
                '\n\n“Yeah, we’ll see how the fight goes. I’m ready for three rounds, but we’ll see. I think if '
                'the finish comes, I’m gonna take the opportunity and finish it.”'
                '\n\nKtikyan said he had about three pounds to lose for the catchweight and felt good about his '
                'cardio. He was also asked if there was a fighter he wanted to model himself after. He said he '
                'tries to take something from every fighter he watches. That gives some context to how he talks '
                'about his own style. He knows what people have seen him do in competition, and he’s still adding '
                'to what he can show them.'
                '\n\nKtikyan says he and his team are working toward a pro debut. He sees amateur cards as a '
                'chance to get used to bigger crowds and more attention while he’s still developing. Lauterbach '
                'is the next test in front of one of those crowds. Burbank will count as No. 6 on his U.S. '
                'résumé. When he sizes up the man across from him, he counts all the others, too.'
            ),
        },
        'brendan-farnsworth-plans-his-get-back-at-unf-37': {
            'published_at': '2026-12-16T20:11:24+00:00',
            'published_on': '2026-12-16',
            'type': 'Interview',
            'title': 'Brendan Farnsworth Plans His Get-Back at UNF 37',
            'summary': (
                'Farnsworth knows Diego Sanchez will bring pressure. In their 170-pound title fight, '
                'he wants to see how Sanchez handles his.'
            ),
            'body': (
                'Brendan Farnsworth and Diego Sanchez have trained together once. Farnsworth remembers it as a '
                'light session, mostly flowing. He came away thinking Sanchez was a good grappler and an '
                'aggressive striker. So when Hotdog Fighting asked whether he expected Sanchez to dictate the '
                'pace at UNF 37, Farnsworth jumped in.'
                '\n\n“I’ve never said that he’s gonna dictate any of that stuff.”'
                '\n\nFarnsworth expects Sanchez to press the action. He also expects to have a say in where it '
                'goes. He told Hotdog Fighting he’s 6–1 heading into their title fight on Saturday, Dec. 19, in '
                'Burbank. He usually fights at 155 pounds and is moving up to 170 against an opponent he thinks '
                'can test him wherever the fight ends up.'
                '\n\n“I feel very confident with him, but he is a dangerous opponent. I would say he’s probably '
                'one of the better, well-rounded opponents that I faced, if not the best well-rounded opponent I '
                'faced. So I think for us, we’re high-level matchups for each other.”'
                '\n\nFarnsworth kept his game plan to himself. He did say he’s looked at his recent fights the '
                'way Sanchez might watch them. If Sanchez sees an exchange he can win or a situation he can keep '
                'forcing, Farnsworth wants to have already spent time there in camp. He’s preparing for the '
                'fighter he’s seen and the one who’s had time to study him back.'
                '\n\nThat’s where the get-back comes in. Farnsworth still thinks about his fourth amateur MMA '
                'fight, when he leaned heavily on his grappling against Weston Quiroz and took his first loss. He '
                'says he’s a different fighter on his feet now. Against someone who can strike and grapple, he’ll '
                'have a chance to show how much has changed.'
                '\n\n“I give equal attention to everything. But I think my striking, especially since that loss, '
                'my striking has really, really developed. And so it’s, yeah, I’ve just kind of grown overall as '
                'a fighter now.”'
                '\n\nFarnsworth grew up on California’s Central Coast and now trains at Black House in Los '
                'Angeles. He recently earned his jiu-jitsu brown belt and teaches at Gracie University. Several '
                'Black House teammates are on the Burbank card, including Nurlan “Crazy Horse” Kismetollayev, who '
                'faces Brayan Ramirez for the middleweight title.'
                '\n\nFarnsworth made his amateur MMA debut with Up Next Fighting in April 2024 and has fought for '
                'the promotion ever since. He remembers what it felt like to be one of the names on an amateur '
                'card. On Saturday, he’ll be the last one to walk out.'
                '\n\n“Yeah, man, it’s a huge honor, especially fighting with UNF. Like I said, I’ve had all my '
                'MMA fights underneath UNF. And I remember when I first started was on an amateur card.”'
                '\n\nFarnsworth wants to fight in the UFC someday, but the next thing he has to figure out is '
                'Sanchez at 170. When Hotdog Fighting asked if he’d be up for a second interview after the fight, '
                'Farnsworth already had a result in mind.'
                '\n\n“Yeah, just let me know, bro. I mean, yeah, we can get together after the fight after I '
                'catch this dub.”'
            ),
        },
        'three-fights-at-unf-37-have-a-little-history': {
            'matchup_pairs': [('Kyle Pearce', 'Michael Williams'), ('Rafayel Ktikyan', 'Colin Lauterbach'),
                              ('Diego Sanchez', 'Brendan Farnsworth')],
            'published_at': '2026-12-13T20:22:00+00:00',
            'published_on': '2026-12-13',
            'scheduled': True,
            'type': 'Card preview',
            'title': 'Three Fights at UNF 37 Have a Little History Between Them',
            'summary': 'The undercard connects Michael Williams, Rafayel Ktikyan and one of the men in the state title main event.',
            'body': (
                'Michael Williams and Rafayel Ktikyan fought each other on an UpNext Fighting card in March'
                " 2024. Ktikyan won a unanimous decision at 145 pounds. On Dec. 19 in Burbank, they're back"
                ' on the same card with different opponents, and the man who handed Ktikyan his first loss is'
                ' fighting for a state title.'
                '\n\nWilliams draws Kyle Pearce at 155 pounds. His November stoppage of Jiquelill Jordan ended a'
                " four-fight skid, and it came on UNF's last show, at Commerce Casino. Pearce has won two in"
                ' a row, most recently a unanimous decision over Moses Gomez at lightweight. For Williams,'
                ' the question is whether that November win can turn into something he carries into 2027.'
                ' Pearce already has a little momentum of his own.'
                "\n\nKtikyan gets Colin Lauterbach at 165 pounds. It's his first scheduled fight since Brendan"
                " Farnsworth submitted him in July. Lauterbach's last recorded bout was a September 2025"
                ' decision win over Mustafaa Bell, so he comes into Burbank after about 15 months away.'
                ' Ktikyan gets a chance to put a loss behind him. Lauterbach gets a chance to pick up where'
                ' he left off.'
                '\n\nBy the time Farnsworth meets Diego Sanchez for the 170-pound state title, two fighters'
                ' connected to his last win will have had their own chances to move forward. That gives the'
                ' undercard a story worth following well before the main event.'
            ),
        },
        'patrick-becker-sergio-perez-unf-37-grappling': {
            'published_at': '2026-12-13T23:22:00+00:00',
            'published_on': '2026-12-13',
            'scheduled': True,
            'type': 'Card preview',
            'title': 'Patrick Becker Is Back in the UNF Cage for a Different Kind of Fight',
            'summary': 'The UNF 1 veteran meets Sergio Perez in a submission grappling match on the Burbank card.',
            'body': (
                'UpNext Fighting still has the full bout between Patrick Becker and Dion Young from UNF 1 on'
                " its YouTube channel. On Dec. 19, Becker is back on the promotion's card in Burbank. This"
                " time he's booked for submission grappling against Sergio Perez."
                "\n\nBecker's history in the sport goes beyond the cage. UCLA Club Sports lists him as a"
                ' Brazilian jiu-jitsu instructor and credits him with a silver medal at the 2012 Pan-Ams.'
                ' Fans who know him from UNF can watch a part of his game that usually has to share time with'
                ' everything else an MMA fight demands.'
                '\n\nThe first exchange is worth watching even if nobody gets close to a submission. Who chooses'
                ' where the match takes place? If one man gets on top, can he keep the other there long'
                ' enough to work? A scramble that looks like a reset from the seats might be the moment one'
                ' of them gets the grip he wanted.'
                '\n\nOn a card with three California amateur state-title bouts, Perez and Becker are easy to'
                " miss on the lineup. Becker was there for UNF's first show. There's a reason to look for him"
                ' on its thirty-seventh.'
            ),
        },
        'what-upnext-fighting-gives-southern-california-fighters': {
            'matchup_pairs': [],  # A promotion profile, not a story about a particular pairing.
            'published_at': '2026-12-14T02:22:00+00:00',
            'published_on': '2026-12-13',
            'scheduled': True,
            'type': 'Feature',
            'title': 'What UpNext Fighting Gives Southern California Fighters',
            'summary': "UNF's return to the Burbank Marriott puts amateur debuts and state-title contenders on the same card.",
            'body': (
                'In October 2022, UpNext Fighting held its first Rising Stars event at the Burbank Marriott.'
                ' Four years later, the promotion is returning to that hotel for UNF 37, with first-time'
                ' amateurs and state-title contenders on the same bill.'
                '\n\nThe Buckner family, Steve Bash, and George Bastrmajyan founded UNF in May 2022. The'
                ' promotion has put on amateur and professional MMA in Southern California, with Burbank and'
                ' Commerce among its recurring stops. On the December card, Diego Nunez is booked for his'
                ' first recorded amateur fight. Farther up the lineup, 5-0 Jovani Castaneda and 4-0 Eduard'
                ' Zohrabyan meet for the California amateur flyweight title. A coach bringing a debutant to'
                ' Burbank and a fan coming to see how two unbeaten fighters handle each other have reasons to'
                ' be in the same room.'
                "\n\nSome of UNF's work happens before the cage goes up. Its website takes applications from"
                ' fighters and gives them a place to find medical and licensing forms. After the show, full'
                ' bouts and clips go up on its YouTube channel, and past cards are available as paid replays.'
                ' That gives a fighter something to send a coach or a matchmaker when the night is over. It'
                ' also gives a fan who remembers a name a way to find that fighter again.'
                "\n\nThat's how a local crowd gets to know an amateur. Someone sees a debut, remembers the name,"
                ' and looks for it on the next card. A few shows later, they might be buying a ticket because'
                ' that fighter is on it.'
            ),
        },
        'eleven-seconds-to-make-a-case-for-the-heavyweight-belt': {
            'published_at': '2026-12-08T19:33:14+00:00',
            'published_on': '2026-12-08',
            'type': 'Card preview',
            'title': 'Eleven Seconds to Make a Case for the Heavyweight Belt',
            'poll_pair': ['John McCain', 'Joseph Nava'],
            'summary': (
                'Joseph Nava’s last fight was over in 11 seconds. John McCain’s last fight ended '
                'in the second round of a state-title bout. On December 19, they’re booked for '
                'three three-minute rounds for the California amateur heavyweight title at UNF 37.'
            ),
            'body': (
                'Nava, who trains at San Clemente Fight House MMA, knocked out Jovan Houston in '
                'July at Gladiator Challenge. That was his first recorded bout since 2022. His '
                'other win came in 49 seconds against Anthony Perez, and the only man to beat '
                'him, Travon Lee, needed a split decision. CAMO lists Nava at 2–1.\n\n'
                'McCain is 2–0 out of San Diego. He won a unanimous decision over Ephraim Ash at '
                '230 pounds in 2024. In October, he stopped Callum Bisping 1:06 into the second '
                'round of a 265-pound state-title bout at Sundown Fights. He’s already shown he '
                'can win after the first horn at the weight he’ll fight at in Burbank.\n\n'
                'The first minute is where the records give you something to watch. If the horn '
                'sounds to end round one, Nava will already have gone longer than in either of '
                'his wins. He’s been there in the Lee fight. What we haven’t seen on his CAMO '
                'record is him getting his hand raised after a fight goes that far.\n\n'
                'UNF 37 is scheduled for 5 p.m. Pacific on Saturday, December 19, at the Burbank Marriott.'
            ),
            'sources': [
                ['Official UNF 37 bout card', 'https://camomma.org/events/unf-37-mv5sus8m'],
                ['Joseph Nava’s CAMO record', 'https://camomma.org/fighters/9e483460-8f13-43d5-b0bd-7e117babefb9'],
                ['John McCain’s CAMO record', 'https://camomma.org/fighters/dae3a981-3f9c-42d0-90e9-aaf6d1088c36'],
            ],
        },
        'kismetollayev-ramirez-the-first-minute': {
            'published_at': '2026-12-08T19:33:14+00:00',
            'published_on': '2026-12-08',
            'type': 'Card preview',
            'title': '99 Seconds, Two Wins: Kismetollayev Meets Ramirez at UNF 37',
            'poll_pair': ['Brayan Ramirez', 'Nurlan Kismetollayev'],
            'summary': (
                'Nurlan Kismetollayev has needed a combined 99 seconds to win two fights. Brayan '
                'Ramirez has won his last two on the scorecards, but his first win took just 38 '
                'seconds. The unbeaten middleweights meet for the 185-pound club title at UNF 37.'
            ),
            'body': (
                'Kismetollayev trains out of Black House in Los Angeles. He stopped Esteban '
                'Aguilar III in 32 seconds at Regime Fight League in August, then took 1:07 to '
                'stop Ruslan Gabaraev on another Regime card in October. That’s the full fight '
                'history CAMO lists for the 2–0 middleweight.\n\n'
                'Ramirez, from Midway City, has seen a few more horns. After his quick TKO over '
                'Jaidon Vo at SparStar MMA, he went three two-minute rounds with Blake Bernard '
                'and won unanimously. Then he went three three-minute rounds with Kevin Qose '
                'at Up Next Fighting in July and won another unanimous decision. He’s 3–0 in '
                'CAMO’s records.\n\n'
                'The title bout is scheduled for three two-minute rounds. If the first round '
                'ends, Kismetollayev will have already been in the cage longer than he was in '
                'those two wins combined. That’s when the corner breaks become worth watching. '
                'Who comes back out having figured something out?\n\n'
                'UNF 37 is scheduled for 5 p.m. Pacific on Saturday, December 19, at the Burbank Marriott.'
            ),
            'sources': [
                ['Official UNF 37 bout card', 'https://camomma.org/events/unf-37-mv5sus8m'],
                ['Nurlan Kismetollayev’s CAMO record', 'https://camomma.org/fighters/6ef5b0e9-dc8e-4aba-b5af-5168a635dd9b'],
                ['Brayan Ramirez’s CAMO record', 'https://camomma.org/fighters/463a247e-af98-4d94-b005-be98acd54326'],
            ],
        },
        'nine-wins-no-losses-one-california-flyweight-title': {
            'published_at': '2026-12-08T19:24:02+00:00',
            'published_on': '2026-12-08',
            'type': 'Card preview',
            'title': 'Nine Wins, No Losses, One California Flyweight Title',
            'poll_pair': ['Eduard Zohrabyan', 'Jovani Castaneda'],
            'summary': (
                'Eduard Zohrabyan has stopped opponents in all three rounds. Jovani Castaneda has gone '
                'to the judges five times, and every time all three picked him. On Saturday, December 19, '
                'the unbeaten flyweights meet at UNF 37 in Burbank for the California amateur state title. '
                'They’re booked for three three-minute rounds at 125 pounds.'
            ),
            'body': (
                'Zohrabyan is 4–0 out of Glendale Fighting Club, and his three TKOs came at three very '
                'different points in a fight. He stopped Elijah Duke 53 seconds into the first round in '
                'March. In July, he put away Andrew Gamboa in the second. Against Jovonny Corona last '
                'year, the stoppage came in the third. He’s won on the scorecards, too, taking a '
                'unanimous decision over Daved Marquez in his first recorded bout.\n\n'
                'Castaneda comes in 5–0 from Team Quest in Temecula. His latest win was a unanimous '
                'decision over Raul Zazueta at King of the Cage in October. He’s already won over '
                'three three-minute rounds, too. He did it against Christian Lanca in June at '
                'Hendo’s Fight Night.\n\n'
                'If this one reaches the third, keep your seat. Castaneda has spent plenty of time '
                'winning rounds with the judges watching, and Zohrabyan has already shown he can end '
                'a fight after the first two horns. If you’re scoring it from your chair, write down '
                'who you have after two. Then see what the last three minutes do to your pick.\n\n'
                'UNF 37 is scheduled to start at 5 p.m. Pacific on Saturday, December 19, '
                'at the Burbank Marriott.'
            ),
            'sources': [
                ['Official UNF 37 bout card', 'https://camomma.org/events/unf-37-mv5sus8m'],
                ['Eduard Zohrabyan’s CAMO record', 'https://camomma.org/fighters/dfb012d0-4370-4449-9e23-9cda459b81aa'],
                ['Jovani Castaneda’s CAMO record', 'https://camomma.org/fighters/30523f07-7b0c-47e0-907e-da1dbe93b3d4'],
            ],
        },
        'sanchez-farnsworth-fifteen-pounds-and-a-state-title': {
            'published_at': '2026-12-06T22:31:48-08:00',
            'type': 'Card preview',
            'published_on': '2026-12-06',
            'title': 'Brendan Farnsworth Moves Up 15 Pounds to Meet Diego Sanchez at UNF 37',
            'poll_pair': ['Diego Sanchez', 'Brendan Farnsworth'],
            'summary': (
                'Brendan Farnsworth has fought seven times on California’s amateur MMA books. All seven were '
                'at 155 pounds. On December 19 in Burbank, the Hawthorne fighter goes up to 170 to face Diego '
                'Sanchez, who has won his last three there. Up Next Fighting puts their state championship '
                'bout at the top of its UNF 37 card.'
            ),
            'body': (
                'Sanchez, the 7–1 amateur out of Van Nuys, has given the judges plenty to score. In April he '
                'beat Krikor Balkian by unanimous decision. In August he went all three rounds with Jaheed '
                'Parker and took another unanimous decision. Sandwiched between those two was a very short '
                'night for the judges. Sanchez stopped Jacob Goode a minute and 48 seconds into the first round.\n\n'
                'Farnsworth has a three-fight streak of his own. The Gracie University fighter went the '
                'distance with Izac Enriquez and Brian Geiger and won every scorecard in both fights. Then '
                'in July he caught Rafayel Ktikyan with a first-round submission. That brought Farnsworth to '
                '6–1 and gave Burbank fans another name to circle on this card. Ktikyan is booked to face '
                'Colin Lauterbach earlier in the evening.\n\n'
                'The fun question is what those fifteen pounds buy either man. If this goes all nine minutes, '
                'both have shown they can win over three judges. If somebody gets an opening early, both '
                'have already sent a recent opponent home before the first break. Who ya got? The show '
                'starts at 5 p.m. Pacific on Saturday, December 19, at the Burbank Marriott.'
            ),
            'sources': [
                ['Up Next Fighting’s main card', 'https://www.upnextfighting.com/events/unf-37'],
                ['Official bout card and venue', 'https://camomma.org/events/unf-37-mv5sus8m'],
                ['Diego Sanchez’s record', 'https://camomma.org/fighters/fd0b2384-1a93-4124-886e-dad1f7766242'],
                ['Brendan Farnsworth’s record', 'https://camomma.org/fighters/695b6309-8915-4363-bb20-7238108065dc'],
            ],
        },
    },
    'mma-559-fights-130-mun6f9ok': {
        'two-paso-robles-lightweights-two-tests-559-fights-130': {
            'published_at': '2026-12-17T06:19:41+00:00',
            'published_on': '2026-12-16',
            'type': 'Card preview',
            'title': 'Two Paso Robles Lightweights, Two Tests at 559 Fights 130',
            'summary': (
                'Ibrahim Peters and Trevon Bridewell won on the same August card. They’ll share a bill again in '
                'Visalia, where two very different matchups await them.'
            ),
            'body': (
                'Ibrahim Peters needed 48 seconds to win his amateur MMA debut. Trevon Bridewell had to wait '
                'until 20 seconds remained in the third round to get his first win. Both submitted their '
                'opponents on the same BeatDown Promotions card in August. Both are from Paso Robles and train '
                'at Virtus BJJ. On Jan. 8, they’ll fight at 155 pounds on the same card again at 559 Fights '
                '130.'
                '\n\nPeters, now 2–0, draws Gemini Lopez, who has seven amateur bouts behind him. Lopez’s last '
                'two fights both ended by first-round submission, one in his favor and one against him, a week '
                'apart. Peters has already shown he can win quickly on the ground. He also won a split decision '
                'over Gabriel Gutierrez at 559 Fights 128 in October. The Lopez fight gives him a different '
                'kind of test. If they get tangled up early, both have already shown they can end a fight '
                'there.'
                '\n\nBridewell meets Brock Cunnings in a matchup of two 1–0 amateurs. Cunnings took a unanimous '
                'decision over Damian Sainz on that same October card, competing at 175 pounds. He’s booked at '
                '155 for Bridewell, who already won his debut at that weight. Cunnings has six minutes of cage '
                'time on his record. Bridewell has five minutes and 40 seconds. Twenty seconds is all that '
                'separates them, and those were the seconds Bridewell didn’t need once he got the submission.'
                '\n\nThe featherweight and heavyweight belts give the Visalia card its title fights. These two '
                'lightweight bouts give fans a chance to see how quickly young amateurs can build on their '
                'first wins. One Paso Robles fighter gets an opponent who’s been around the regional scene. The '
                'other gets somebody at almost exactly the same point in his career.'
            ),
        },
        'erique-arroyo-diego-perez-castaneda-559-fights-130': {
            'published_at': '2026-12-17T06:14:54+00:00',
            'published_on': '2026-12-16',
            'type': 'Card preview',
            'title': 'Erique Arroyo Gets the Next Shot at Diego Perez Castaneda’s Unbeaten Record',
            'summary': (
                'The two featherweights won on the same October card. On Jan. 8 in Visalia, they’ll fight each '
                'other for the 559 Fights club title.'
            ),
            'body': (
                'Erique Arroyo fought all six minutes against Devin Guerrero in October. Two bouts later, Diego '
                'Martel Perez Castaneda was done in 34 seconds. Arroyo won a unanimous decision. Perez '
                'Castaneda beat Robert Baez by technical decision. Both left 559 Fights 128 with a win, and now '
                'they’re booked to meet at 559 Fights 130.'
                '\n\nPerez Castaneda is 3–0, with all three wins coming under the 559 Fights banner. The Tulare '
                'featherweight took a split decision over Anthony Martinez in August and knocked out Ignacio '
                'Espinoza in 54 seconds in September. The Baez result was the shortest of the three, but the '
                'Espinoza fight is the one that shows how quickly Perez Castaneda can end a bout. He’s also had '
                'to sit through a split decision and hear his name read. He’s had both experiences in his first '
                'three fights.'
                '\n\nArroyo has been through more of the regional circuit. The Fresno fighter is 4–3 and has '
                'three unanimous decision wins. He’s also fought a full nine minutes at featherweight, '
                'including a split-decision loss to German Taboada last April. Arroyo came into the Guerrero '
                'fight off two losses and won it on every scorecard. That’s the version of Arroyo that makes '
                'this matchup interesting. He’s had a rough stretch in the same promotion and knows what it '
                'takes to get a win there again.'
                '\n\nThe title fight is scheduled for three three-minute rounds. If Arroyo can keep it close '
                'into the third, we’ll get to see Perez Castaneda in the longest fight of his amateur career. '
                'If Perez Castaneda can get ahead early, Arroyo will have to find a way to take rounds back. '
                'Either way, the two men who won on the same October card have something new to settle in '
                'Visalia.'
                '\n\nFight night is Friday, Jan. 8, at the Visalia Convention Center. The promoter lists '
                'general admission doors at 5 p.m. Pacific and the first fight at 5:15 p.m.'
            ),
        },
        'gutierrez-macleod-and-the-extra-minute': {
            'published_at': '2026-12-07T07:24:33-08:00',
            'type': 'Card preview',
            'published_on': '2026-12-07',
            'title': 'Gutierrez, MacLeod and the Extra Minute at 559 Fights 130',
            'poll_pair': ['Miguel Gutierrez', 'Brycen MacLeod'],
            'summary': (
                'The last two times Miguel Gutierrez got two minutes into round three, his work was done. '
                'Both fights ended there, and he won every scorecard. If he gets to that point against '
                'Brycen MacLeod on January 8 in Visalia, he’ll still have a minute to go. They meet for the '
                'heavyweight club title over three three-minute rounds in the main event of 559 Fights 130.'
            ),
            'body': (
                'Even Gutierrez’s one stoppage came at almost the same moment. In February, the Bakersfield '
                'heavyweight stopped Jairo Aguilar at 1:59 of round three. Next came the decisions over '
                'Isidro Sanchez in April and Nathaniel Olivas in September. Look down the Warrior Academy '
                'fighter’s 3–0 CAMO record and the finishing times read 1:59, 2:00 and 2:00, all in '
                'the third round.\n\n'
                'MacLeod has a reason to stick around for the third, too. In October, the 805-MMA fighter '
                'from Thousand Oaks stopped Ashstin Johnson 80 seconds into the final round. It was his '
                'first fight back from an April loss to Callum Bisping. He’s ended one in the second, '
                'too, stopping Keagon Smith Sims in February. MacLeod built his 3–1 CAMO record with '
                'Regime Fight League. Now he comes to the promotion where Gutierrez earned all three wins.\n\n'
                'Fans driving in from Tulare or Fresno have another belt to watch. At featherweight, Tulare’s '
                'unbeaten Diego Martel Perez Castaneda meets Fresno’s Erique Arroyo for the 145-pound '
                'club title. General admission opens at 5 p.m. Pacific at the Visalia Convention Center. '
                'First bell is at 5:15.'
            ),
            'sources': [
                ['559 Fights announcement and tickets', 'https://www.eventbrite.com/e/559-fights-130-next-gen-6-mma-live-visalia-convention-center-tickets-2005551474448'],
                ['Official bout card', 'https://camomma.org/events/559-fights-130-mun6f9ok'],
                ['Miguel Gutierrez’s record', 'https://camomma.org/fighters/f31c42dc-f6d2-4c0a-9c01-ffcb5f40b43f'],
                ['Brycen MacLeod’s record', 'https://camomma.org/fighters/5c22d286-c055-4a1f-b7f7-67fa2f701827'],
            ],
        },
    },
    'mma-fxc-mma-mw5k3ndt': {
        'juarez-todorov-featherweight-title-wheatland': {
            'published_at': '2026-12-17T19:18:46+00:00',
            'published_on': '2026-12-17',
            'type': 'Card preview',
            'title': 'Ernie Juarez Has a 4–0 Challenger in Wheatland',
            'summary': (
                'Tsvetomir Todorov meets the 10–4 Juarez for the FXC featherweight title at Hard Rock '
                'Live.'
            ),
            'body': (
                'Ernie Juarez has 14 professional fights behind him. Tsvetomir Todorov has four, and he’s '
                'won all four. They’re booked for the pro featherweight title at Hard Rock Live in '
                'Wheatland on Jan. 23.\n\n'
                'Todorov has kept a clean record through his first four fights, but comparing the two by '
                'win percentage tells you very little about how that booking was made. Juarez has had '
                'enough fights to know what an opponent looks like after the first plan falls apart. '
                'Todorov is getting the chance to answer that kind of problem early in his pro career. '
                'That’s the draw of the main event on a card that also has Sabrina Cunha and Veronica '
                'Mendoza at strawweight.'
            ),
        },
        'bring-a-scorecard-for-cunha-vs-mendoza': {
            'published_at': '2026-12-07T07:24:33-08:00',
            'type': 'Card preview',
            'published_on': '2026-12-07',
            'title': 'Bring a Scorecard for Sabrina Cunha vs. Veronica Mendoza',
            'poll_pair': ['Sabrina Cunha', 'Veronica Mendoza'],
            'summary': (
                'Sabrina Cunha and Veronica Mendoza have won seven fights between them in CAMO’s record book. '
                'Seven times, they’ve had to wait for someone to read the scorecards. The two amateur '
                'strawweights meet over three three-minute rounds on January 23 in Wheatland, where FXC '
                'is putting on West Coast Fighting 19.'
            ),
            'body': (
                'Mendoza knows what it’s like to hear two different verdicts against the same opponent. '
                'In 2017 she lost a split decision to Stacy Moran. Nearly eight years later they met again, '
                'this time at Tech CU Arena in Mendoza’s hometown of San Jose. All three judges picked '
                'Mendoza. The Fightcraft fighter comes to Wheatland at 4–4 in CAMO’s book. Her last two '
                'decisions were close enough for the judges to disagree both times. Lexxi Moncada edged '
                'her at 115 in August, then Mendoza went up to 125 and beat Kimberly Padilla by majority '
                'decision in October.\n\n'
                'Cunha, who fights out of MMA Gold in Rescue, has already won on a FirePower card. She '
                'beat Callie Swarthout at 125 on the A1 Combat Prospect Series in May 2025. Her most '
                'recent outing gives fans a better comparison for this one. At 115 pounds on October 24, '
                'she went nine minutes with Marlene Gutierrez at King of the Cage and got a unanimous '
                'decision. That brought her CAMO record to 3–1.\n\n'
                'FXC is bringing West Coast Fighting back after ten years. Ernie Juarez and Tsvetomir '
                'Todorov headline the pro side for the featherweight title. Doors at Hard Rock Live '
                'open at 4 p.m. Pacific on Saturday, January 23. First fight is at 5.'
            ),
            'sources': [
                ['West Coast Fighting 19 show details', 'https://fxc.show/events/6a9db06d39edb467480dc89b'],
                ['Official amateur bout listing', 'https://camomma.org/events/fxc-mma-mw5k3ndt'],
                ['Sabrina Cunha’s record', 'https://camomma.org/fighters/dc3d35db-dfec-4e75-bc35-7e6df2ca1195'],
                ['Veronica Mendoza’s record', 'https://camomma.org/fighters/07c468f9-1d3f-4dbb-a83a-6a9833a64c6c'],
                ['Mendoza–Moran rematch in San Jose', 'https://camomma.org/events/wc-productions-l1767'],
            ],
        },
    },
}


for event_slug, features in WINTER_COVERAGE.items():
    ARTICLES_BY_EVENT.setdefault(event_slug, {}).update(features)


def has_final_lineup(event):
    """A finalized archive supersedes every earlier version of the lineup."""
    return bool(event.get('lineup_final')) and 'archived_lineup' in event


def event_bout_lineup(event, official):
    curated = []
    for number, (red, blue, weight, story_slug) in enumerate(event.get('bouts', ()), 1):
        division = event.get('bout_disciplines', {}).get((red, blue))
        details = ' · '.join(filter(None, (division, f'{weight} lb' if weight is not None else '')))
        if (red, blue) == event.get('club_title_bout'):
            details += ' · Club title'
        curated.append(dict(number=number, red=red, blue=blue, details=details,
                            anchor=f'bout-{number}', story_slug=story_slug))
    if has_final_lineup(event) or ('archived_lineup' in event and not official):
        official = event['archived_lineup']
    if official is None:
        return curated

    # Keep published interview links tied to the same pairing if the card is reordered.
    links = {frozenset((bout['red'], bout['blue'])): (bout['anchor'], bout['story_slug']) for bout in curated}
    results = {frozenset((bout['red'], bout['blue'])): bout['result']
               for bout in event.get('archived_lineup', ()) if bout.get('result')}
    lineup = []
    for bout in official:
        prefix = 'lineup-bout' if curated else 'bout'
        pair = frozenset((bout['red'], bout['blue']))
        anchor, story = links.get(pair, (f"{prefix}-{bout['number']}", None))
        lineup.append(dict(bout, anchor=anchor, story_slug=story, result=results.get(pair)))
    return lineup


def supplemental_bouts(event):
    """Keep separate promoter bouts without restoring a superseded matchup."""
    bouts = event.get('promoter_bouts', ())
    if not bouts or not has_final_lineup(event):
        return bouts

    def name(value):
        return ' '.join((value or '').casefold().split())

    fought = {name(bout[side]) for bout in event['archived_lineup'] for side in ('red', 'blue')}
    return [bout for bout in bouts if name(bout['red']) not in fought and name(bout['blue']) not in fought]


def research_promoter_bouts(event, pairs):
    """Include explicitly sourced promoter pairings in the research roster once."""
    seen = {frozenset(pair) for pair in pairs}
    bouts = []
    for bout in supplemental_bouts(event):
        pair = frozenset((bout['red'], bout['blue']))
        if bout.get('research') and len(pair) == 2 and all(pair) and pair not in seen:
            bouts.append(bout)
            seen.add(pair)
    return bouts
