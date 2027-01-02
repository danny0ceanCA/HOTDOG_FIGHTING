"""Idaho, Nevada and Utah cards announced by promoters, venues and commissions."""

UTAH_COMMISSION_CALENDAR = (
    'https://community.utah.gov/wp-content/uploads/2026/12/'
    'PSUAC_Calendar_Updated_FIERCE_2027-1.pdf'
)

CARDS = {
    'ut-fierce-fc-55': {
        'state': 'ut', 'category': 'mma', 'sport': 'MMA',
        'title': 'Fierce FC 55', 'date': '2026-12-12',
        'venue': 'Salt Lake Masonic Temple, Salt Lake City, UT',
        'official_url': 'https://www.fiercefightingchampionship.com/tickets-dec-12th-masonic-temple',
        'source': 'Fierce Fighting Championship',
        'tapology_url': 'https://www.tapology.com/fightcenter/events/150119-fierce-fc-55',
        'lineup_note': 'The pairing for Talon Carvalho follows the promoter’s poster, which names Victor Flores.',
        'bouts': [
            ('Kent Mafileo', 'Phillip Latu', None, None),
            ('Talon Carvalho', 'Victor Flores', None, None),
            ('Jett Swain', 'Michael Pfeiffer', None, None),
            ('Brody Gourson', 'Masen Hansen', None, None),
            ('Hunter Birdsley', 'Dillhan Tiedeman', None, None),
            ('Brock Labrum', 'Josh Hernandez', None, None),
            ('Ryker Church', 'Landen Nez', None, None),
            ('Eric Lazo', 'Agamyrat Atayev', None, None),
            ('Pouya Bahamin', 'Ben Evans', None, None),
            ('Carston Olsen', 'Kevin Wilson', None, None),
            ('Blake Mitchell', 'Mark Gonzalez', None, None),
            ('Levi Hunick', 'Roman Rowell', None, None),
        ],
    },
    'ut-rival-series-vi': {
        'state': 'ut', 'category': 'boxing', 'sport': 'Pro Boxing',
        'title': 'Rival Series VI', 'date': '2026-12-12',
        'venue': 'Golden Spike Event Center, Ogden, UT',
        'official_url': 'https://app.fightbook.com/events/c24f18fe-b26b-476c-970a-9d0f87f2cb8c',
        'source': 'Promoter bout card on FightBook',
        'tapology_url': 'https://www.tapology.com/fightcenter/events/150112-rival-series-vi',
        'research_holds': [('Emmanuel Gonzalez', 'Orlando Ambriz')],
        'lineup_note': 'The promoter has named both boxers in two matchups. Six other bouts await opponents.',
        'bouts': [
            ('Bobby Tabile', 'Armando Huerta', None, None),
            ('Emmanuel Gonzalez', 'Orlando Ambriz', None, None),
        ],
    },
    'id-front-street-fights-37': {
        'state': 'id', 'category': 'mma', 'sport': 'MMA',
        'title': 'Front Street Fights 37', 'date': '2026-12-18',
        'venue': 'Idaho Central Arena, Boise, ID',
        'official_url': (
            'https://combatreg.com/events/Front-Street-Fights-37:'
            '7568e585-f0b8-4ff0-8ea0-5ee7abc7c880'
        ),
        'source': 'Combat Registry bout card',
        'verification': 'Commission listed', 'source_checked_on': '2026-12-08',
        'lineup_sources': [('Idaho Athletic Commission sanctioned-event calendar', 'https://dopl.idaho.gov/mec-category/athletic-commission/'),
                           ('Idaho Central Arena event page', 'https://idahocentralarena.com/events/front-street-fights-37/')],
        'tapology_url': 'https://www.tapology.com/fightcenter/events/146891-front-street-fights-37',
        'research_holds': [('Mohammed Neamat', 'Hayden Hazell')],
        'bouts': [
            ('Derek Meunier', 'Travis Arellano', None, None),
            ('Reese Bandurraga', 'Marco Martinez', None, None),
            ('Branden Tupou', 'Kiyren McKee', None, None),
            ('Dominick Stoff', 'Lance Taylor', None, None),
            ('Jace Cabana', 'Gavin Hazell', None, None),
            ('Joe Hippler', 'Nicholas Ruddell', None, None),
            ('Seth Dempsay', 'Jordan King', None, None),
            ('Mohammed Neamat', 'Hayden Hazell', None, None),
            ('Hunter Edwards', 'Eric Hungary', None, None),
        ],
    },
    'ut-steelfist-fight-night-2027-01-23': {
        'state': 'ut', 'category': 'mma', 'sport': 'Hybrid MMA',
        'title': 'SteelFist Fight Night', 'date': '2027-01-23',
        'venue': 'The Union Event Center, Salt Lake City, UT',
        'official_url': UTAH_COMMISSION_CALENDAR + '#page=2',
        'source': 'Utah Athletic Commission',
        'lineup_note': 'The commission has listed the event. Announced matchups will appear here.',
        'bouts': [],
    },
    'ut-fierce-fc-56': {
        'state': 'ut', 'category': 'mma', 'sport': 'MMA',
        'title': 'Fierce FC 56', 'date': '2027-02-06',
        'venue': 'Black Rock Mountain Resort, Heber City, UT',
        'official_url': 'https://www.fiercefightingchampionship.com/event-calendar/2027/2/6/fierce-fc-56',
        'source': 'Fierce Fighting Championship',
        'lineup_note': 'Fierce has announced the date and venue. Matchups are pending.',
        'bouts': [],
    },
    'nv-king-of-the-cage-future-legends-70': {
        'state': 'nv', 'category': 'mma', 'sport': 'MMA',
        'title': 'King of the Cage: Future Legends 70', 'date': '2027-02-06',
        'venue': 'Silver Legacy Casino, Reno, NV',
        'official_url': 'https://www.kingofthecage.com/',
        'source': 'King of the Cage event announcement',
        'verification': 'Promoter announced', 'source_checked_on': '2027-01-01',
        'lineup_sources': [('Silver Legacy Casino ticket listing',
                            'https://www.ticketmaster.com/king-of-the-cage-future-legends-reno-nevada-'
                            '02-06-2027/event/39006588D5EB51C8')],
        'bouts': [],
    },
    'id-king-of-the-cage-2027-02-18': {
        'state': 'id', 'category': 'mma', 'sport': 'MMA',
        'title': 'King of the Cage', 'date': '2027-02-11',
        'venue': "Coeur d'Alene Casino Resort Hotel, Worley, ID",
        'official_url': 'https://www.kingofthecage.com/',
        'source': 'King of the Cage event announcement',
        'lineup_sources': [('Coeur d’Alene Casino event listing',
                            'https://www.cdacasino.com/event/king-of-the-cage-february/')],
        'lineup_note': 'King of the Cage has announced the venue. Fighter matchups are pending.',
        'bouts': [],
    },
    'ut-crown-fc-18': {
        'state': 'ut', 'category': 'mma', 'sport': 'Hybrid MMA',
        'title': 'CFC 18: Showdown at Legacy', 'date': '2027-02-20',
        'venue': 'Grafton Building, Washington County Fairgrounds, Hurricane, UT',
        'official_url': 'https://www.crownfc.net/events/cfc-18',
        'source': 'Crown Fighting Championships',
        'lineup_note': 'Crown is finalizing the lineup.',
        'bouts': [],
    },
}
