"""Public events reviewed for the December 8 through April 8 Regional pilot."""

from regional_pilot_lineups import (
    ELEVATE, FURY_127, IGNITE_115, LONE_STAR, PEAK_56_AMATEUR, PEAK_56_PRO, TEXAS_FIGHT_LEAGUE,
)


CHECKED_ON = '2026-12-08'
MINNESOTA = ('Minnesota Office of Combative Sports calendar',
             'https://www.dli.mn.gov/our-areas-service/combative-sports/calendar-combative-sports-events')
MISSOURI = ('Missouri Office of Athletics calendar', 'https://pr.mo.gov/boards/athletics/Calendar.pdf')
FLORIDA = ('Florida Athletic Commission professional calendar',
           'https://www2.myfloridalicense.com/athletic-commission/commission-upcoming-events-professional/')
FURY = ('Fury FC event announcement', 'https://www.furyfc.tv/events')
SOCA = ('SOCA Fights schedule', 'https://socafights.com/upcoming-events/')
FIERCE = ('Fierce Fighting Championship', 'https://www.fiercefightingchampionship.com/event-calendar')
SHAMROCK = ('Shamrock FC schedule', 'https://shamrockfightingchampionships.com/')
PEAK = ('Peak Fighting Championship announcement',
        'https://www.peakfighting.com/news/peak-fighting-championship-makes-its-first-stop-of-2027-in-frisco-texas')


def registry(event_id):
    return 'Combat Registry bout card', f'https://combatreg.com/events/{event_id}'


def card(state, title, day, venue, source, *, sport='MMA', starts_at=None,
         status='Promoter announced', sources=(), bouts=(), tapology=None, note='', holds=()):
    category = 'mma' if 'MMA' in sport else 'boxing'
    event = dict(state=state, category=category, sport=sport, title=title, date=day, venue=venue,
                 source=source[0], official_url=source[1], calendar_pilot=True,
                 source_checked_on=CHECKED_ON, verification=status, starts_at=starts_at,
                 details=sport, lineup_sources=sources, lineup_note=note,
                 research_holds=holds,
                 bouts=[(red, blue, None, None) for red, blue, _ in bouts],
                 bout_disciplines={(red, blue): details for red, blue, details in bouts if details})
    if tapology:
        event['tapology_url'] = tapology
    return event


CARDS = {
    'co-young-guns-boxing-2026-12-17': card(
        'co', 'Young Guns Pro Boxing Showcase', '2026-12-17',
        'Norris Penrose Event Center, Colorado Springs, CO',
        ('Norris Penrose Event Center',
         'https://www.norrispenrose.com/events/young-guns-pro-boxing-showcase'),
        sport='Pro Boxing',
        starts_at='2026-12-17T18:00:00-07:00',
        sources=(
            ('FightAnnex matchup listing', 'https://fightannex.com/en/fights/2026-12-17-troy-nash-vs-adan-gonzales'),
        ),
        bouts=(
            ('Troy Nash', 'Adan Gonzales', 'Reported professional boxing matchup'),
        ),
        note='The venue confirms Nash’s appearance. FightAnnex lists Gonzales as his opponent.',
    ),
    'boxing-931486': dict(card(
        'co', '2026 Colorado State Silver Gloves Tournament', '2026-12-18',
        'Centennial Leasing & Sales, Windsor, CO',
        ('USA Boxing event listing',
         'https://usaboxing.webpoint.us/wp15/Events2/ViewEvt-wp.php?EventID=931486'),
        sport='Amateur Boxing',
        status='USA Boxing sanctioned',
    ), end_date='2026-12-20'),
    'ga-nfc-194': card(
        'ga', 'NFC 194', '2026-11-13',
        'Live! at The Battery Atlanta, Atlanta, GA',
        ('Sherdog NFC 194 results',
         'https://www.sherdog.com/events/NFC-194-National-Fighting-Championship-194-115590'),
        sport='MMA',
        status='Completed',
    ),
    'ga-ennis-kelly-2027-02-27': card(
        'ga', 'Matchroom Boxing: Ennis vs. Kelly', '2027-02-27',
        'State Farm Arena, Atlanta, GA',
        ('Matchroom Boxing event announcement',
         'https://www.matchroomboxing.com/news/boots-kelly-meet-in-unification-blockbuster-on-feb-27-in-atlanta/'),
        sport='Pro Boxing',
        bouts=(
            ('Jaron Ennis', 'Josh Kelly', 'WBA, WBO and IBF super-welterweight titles'),
        ),
    ),
    'boxing-754936': dict(card(
        'ga', 'Buddy Davis Invitational Tournament', '2027-02-06',
        'Anderson Park Gymnasium, Atlanta, GA',
        ('USA Boxing event listing',
         'https://usaboxing.webpoint.us/wp15/Events2/ViewEvt-wp.php?EventID=754936'),
        sport='Amateur Boxing',
        status='USA Boxing sanctioned',
    ), end_date='2027-02-07'),
    'boxing-930479': card(
        'nj', 'Seasons Beatings', '2026-12-12',
        'Team Gladiator, Forked River, NJ',
        ('Team Gladiator bout sheet',
         'https://www.matchmyboxer.com/bout_sheet/5148'),
        sport='Amateur Boxing',
        starts_at='2026-12-12T13:00:00-05:00',
        status='USA Boxing sanctioned',
        sources=(
            ('USA Boxing event listing', 'https://usaboxing.webpoint.us/wp15/Events2/ViewEvt-wp.php?EventID=930479'),
        ),
        bouts=(
            ('Jahzair Williams', 'Michael Edwards', '125 lb amateur boxing'),
        ),
        note='See the organizer’s bout sheet for the full lineup.',
    ),
    'nj-brick-city-fight-night-8': card(
        'nj', 'Brick City Fight Night Round 8', '2027-01-30',
        'Robert Treat Hotel, Newark, NJ',
        ('Rising Star Promotions announcement',
         'https://www.rspboxing.com/'),
        sport='Pro Boxing',
        note='The promoter has announced the date and venue. The bout sheet is pending.',
    ),
    'oh-night-to-remember-iii': card(
        'oh', 'A Night to Remember III', '2026-12-11',
        'LaCentre, Westlake, OH',
        ('Promoter’s event listing',
         'https://www.eventbrite.com/e/a-night-to-remember-iii-professional-boxing-at-lacentre-westlake-tickets-2002303382317'),
        sport='Pro Boxing',
        note='The promoters advertise Amir, Ibrahim and Adel Mason on the card.',
    ),
    'boxing-930105': card(
        'oh', 'The Awakening', '2026-12-19',
        'Muskingum County Fairgrounds, Zanesville, OH',
        ('USA Boxing event listing',
         'https://usaboxing.webpoint.us/wp15/Events2/ViewEvt-wp.php?EventID=930105'),
        sport='Pro-am Boxing',
        status='USA Boxing sanctioned',
        sources=(
            ('WHIZ event reporting', 'https://www.whiznews.com/father-and-son-step-into-squared-circle-as-the-awakening-brings-boxing-back-to-zanesville/'),
        ),
    ),
    'pa-art-of-war-50': card(
        'pa', 'Art of War Cage Fighting 50', '2026-12-12',
        'Valley Forge Casino Resort, King of Prussia, PA',
        ('Combat Registry event listing',
         'https://www.combatreg.com/events/ART-OF-WAR-50:b6e50a5a-c011-4c87-af3e-03737b1bc3e0'),
        sport='Pro-am MMA',
        status='Commission registry listed',
        sources=(
            ('Promoter matchup announcement', 'https://imginn.com/p/DgG_XtXhYtC/'),
        ),
        bouts=(
            ('Mikeal Kennedy', 'Travis Foster', 'Vacant middleweight title'),
        ),
    ),
    'pa-south-philly-showdown-3': card(
        'pa', 'South Philly Showdown Round 3', '2026-12-11',
        '2300 Arena, Philadelphia, PA',
        ('Rising Star Promotions announcement',
         'https://www.rspboxing.com/'),
        sport='Pro Boxing',
        starts_at='2026-12-11T19:00:00-05:00',
        bouts=(
            ('Gabriel Maestre', 'Shinard Bunch', 'Welterweight · 8 rounds'),
            ('Thomas Blumenfeld', 'Oscar Barajas', 'Reported lightweight matchup'),
            ('Kahshad Elliott', 'Demarcus Layton', 'Reported super-welterweight matchup'),
        ),
    ),
    'pa-brown-ramirez-payan-2027-01-09': card(
        'pa', '2300 Arena Boxing: Brown vs. Ramirez Payan', '2027-01-09',
        '2300 Arena, Philadelphia, PA',
        ('FightAnnex matchup listing',
         'https://fightannex.com/en/fights/2027-01-09-rasheen-brown-vs-andy-ramirez-payan'),
        sport='Pro Boxing',
        status='Reported matchup',
        sources=(
            ('Regional boxing schedule', 'https://betnomicsmma.com/boxing/promotions/'),
        ),
        bouts=(
            ('Rasheen Brown', 'Andy Ramirez Payan', 'Super featherweight · Reported main event'),
        ),
    ),
    'ca-fight-club-oc-2026-12-10': card(
        'ca', 'Fight Club OC', '2026-12-10', 'The Hangar at OC Fair & Event Center, Costa Mesa, CA',
        ('SOCA Fights official card', 'https://socafights.com/events/fight-club-oc-december-10-2026/'),
        sport='Pro MMA & Boxing', status='Commission listed', starts_at='2026-12-10T19:00:00-08:00',
        sources=(('California State Athletic Commission schedule', 'https://dca.ca.gov/csac/events/events.pdf#page=2'),),
        tapology='https://www.tapology.com/fightcenter/events/147529-fight-club-oc',
        bouts=(('Jordan Fuentes', 'Erick Nogueda Araujo', 'Boxing · Flyweight · 6 rounds'),
               ('Raymon Rivas', 'Bryan Albarran', 'Boxing · Lightweight title · 6 rounds'),
               ('Johnny Canas', 'Willmank Canonico Brito', 'Boxing · Super lightweight · 6 rounds'),
               ('Miguel Ceja', 'Jesse Velazquez', 'MMA · Bantamweight · 3 rounds'),
               ('Nikolai Terteryan', 'Brian Damian Chaves', 'Boxing · Super welterweight · 6 rounds'),
               ('Keith Berry', 'Mukater Katulusi', 'Boxing · Cruiserweight · 4 rounds'),
               ('Sebastian Terteryan', 'Cristian Perez Hernandez', 'Boxing · Super welterweight · 4 rounds')),
        note='Pairings and full names follow the promoter’s current card. Tapology lists abbreviated names for several boxers.'),
    'ca-fight-club-oc-2027-02-11': card(
        'ca', 'Fight Club OC', '2027-02-11', 'The Hangar at OC Fair & Event Center, Costa Mesa, CA',
        SOCA, sport='Pro MMA & Boxing'),
    'ca-fight-club-oc-2027-04-08': card(
        'ca', 'Fight Club OC', '2027-04-08', 'The Hangar at OC Fair & Event Center, Costa Mesa, CA',
        SOCA, sport='Pro MMA & Boxing'),
    'id-front-street-fights-38': card(
        'id', 'Front Street Fights 38', '2027-02-12', 'Idaho Central Arena, Boise, ID',
        ('Idaho Athletic Commission event notice',
         'https://dopl.idaho.gov/events/idaho-athletic-commission-sanctioned-event-3-844-685-169-283-445/'),
        status='Commission tentative',
        sources=(('Idaho Central Arena', 'https://idahocentralarena.com/front-street-fights/'),)),
    'id-fierce-fc-2027-03-27': dict(card(
        'id', 'Fierce FC 58', '2027-03-27', 'Mountain America Center, Idaho Falls, ID',
        ('Fierce Fighting Championship', 'https://www.fiercefightingchampionship.com/event-calendar/2027/3/27/fierce-fc-58')),
        source_checked_on='2027-01-01'),
    'ut-fierce-fc-2027-03-13': card(
        'ut', 'Fierce Fighting Championship', '2027-03-13', 'Salt Lake Masonic Temple, Salt Lake City, UT', FIERCE),
    'tx-elevate-fight-night-23': card(
        'tx', 'Elevate Fight Night 23', '2026-12-11', 'ULH Event Center, Houston, TX',
        registry('Elevate-Fighting-Championship-Amateur-Series-23:2cd53a05-faf1-46d9-914d-2ecad565cc2e'),
        sport='Amateur MMA & Muay Thai', status='Commission registry listed',
        starts_at='2026-12-11T19:30:00-06:00',
        sources=(('Elevate event registration', 'https://elevate-fc.tv/registration-december-11th-2026/'),),
        tapology='https://www.tapology.com/fightcenter/events/150622-elevate-fight-night-23', bouts=ELEVATE,
        note='Pairings follow the commission registry. Tapology also lists 13 of the 14 pairings, with some spelling differences.'),
    'tx-lone-star-fight-league-7': card(
        'tx', 'Lone Star Fight League 7', '2026-12-12', 'The Pagoda Event Center, Grand Prairie, TX',
        registry('Lone-Star-Fight-League-7:6d306f13-8edb-4523-9e03-6be30e0d1eb0'),
        sport='MMA & Kickboxing', status='Commission registry listed',
        sources=(('Lone Star Fight League calendar', 'https://www.lonestarfightleague.com/events'),),
        tapology='https://www.tapology.com/fightcenter/events/149657-lone-star-fight-league-7', bouts=LONE_STAR),
    'tx-texas-fight-league-7': card(
        'tx', 'Texas Fight League 7', '2026-12-19', 'Amigoland Event Center, Brownsville, TX',
        registry('TFL-7:570c64b8-7fe2-4407-bda8-ff047747e001'),
        sport='Pro-am MMA & kickboxing', status='Commission registry listed',
        tapology='https://www.tapology.com/fightcenter/events/148986-tfl-7', bouts=TEXAS_FIGHT_LEAGUE,
        note='The commission registry’s mixed card lists the matchups. Tapology lists the event date.'),
    'tx-fury-fc-127': card(
        'tx', 'Fury FC 127', '2027-01-15', 'Gilley’s Dallas, Dallas, TX', FURY,
        sport='Pro-am MMA', status='Commission registry listed', starts_at='2027-01-15T17:15:00-06:00',
        sources=(registry('Fury-Fighting-Championship-127-Dallas-TX:1d20443a-bb6d-4ea1-a837-e75384b4e867'),),
        tapology='https://www.tapology.com/fightcenter/events/149908-fury-fc-127-calderon-vs-jioev',
        bouts=FURY_127, note='The commission registry and Tapology list these 16 pairings. The promoter also advertises Engbrock vs. Alderete, which is awaiting a matching bout listing.'),
    'tx-peak-fighting-56': card(
        'tx', 'Peak Fighting Championship 56', '2027-01-23', 'Fifth Third Arena, Frisco, TX', PEAK,
        sport='Pro-am MMA', status='Commission registry listed', starts_at='2027-01-23T17:00:00-06:00',
        sources=(registry('PFC-56:04a983f4-16f3-47f5-a781-e06b78a99ff2'),
                 registry('PFC-56-Amateur-Series:ad782a2a-ee19-4a3f-807c-4098bea686cf')),
        tapology='https://www.tapology.com/fightcenter/events/150127-peak-fighting-56',
        bouts=(*PEAK_56_PRO, *PEAK_56_AMATEUR),
        note='The commission registry has professional and amateur listings for the same show. Tapology covers the professional card.'),
    'tx-fury-amateur-series-63': card(
        'tx', 'Fury Amateur Series 63', '2027-01-31', 'Imagen Venues, Houston, TX', FURY,
        sport='Amateur MMA', starts_at='2027-01-31T13:00:00-06:00',
        note='Fury lists Nguyen vs. Aboodi and Ortega vs. Vasquez. Full names are pending verification.'),
    'tx-texas-clash-30': card(
        'tx', 'Texas Clash XXX', '2027-02-27', 'San Patricio County Fairgrounds, Sinton, TX',
        registry('Texas-Clash-XXX:7378b606-cdc8-4973-84a0-d9bb99bf2aa8'),
        sport='MMA & other combat sports', status='Commission registry listed',
        starts_at='2027-02-27T19:00:00-06:00'),
    'fl-boxlab-project-series-2026-12-10': card(
        'fl', 'Project Series: Diaz vs. Chaves', '2026-12-10', 'Caribe Royale Orlando, Orlando, FL',
        ('Matchroom Boxing card announcement',
         'https://www.matchroomboxing.com/news/chaves-fights-diaz-in-latest-project-series-event-in-orlando/'),
        sport='Pro Boxing', status='Commission listed', sources=(FLORIDA,),
        tapology='https://www.tapology.com/fightcenter/events/150225-barrientes-vs-vallecillo',
        bouts=(('Christopher Diaz', 'Alan Chaves', 'WBO International lightweight title'),
               ('Angel Barrientes', 'Alex Vallecillo', 'Junior featherweight title · 10 rounds'),
               ('Roberto Gomez', 'Jeremy Adorno', 'Junior lightweight · 8 rounds'),
               ('Quincey Williams', 'Eric Sanchez', 'Super welterweight · 8 rounds'),
               ('Brandon Ortiz', 'Martel Washpun', 'Junior featherweight · 4 rounds'),
               ('Pedro Veitia', 'Willie Jones', 'Middleweight · 6 rounds'))),
    'fl-bkfc-97-hollywood': card(
        'fl', 'BKFC 97 Hollywood: Henry vs. Collard', '2026-12-11',
        'Hard Rock Live, Hollywood, FL',
        ('Bare Knuckle Fighting Championship official card', 'https://www.bkfc.com/events/bkfc-hollywood-3'),
        sport='Pro Bare-Knuckle Boxing', starts_at='2026-12-11T19:00:00-05:00',
        bouts=(('Bryce Henry', 'Clay Collard', 'Welterweight · Main event'),
               ('Gorjan Slaveski', 'Joe Elmore', 'Welterweight · Co-main event'),
               ('Jessica Eye', 'Sofia Landi', 'Flyweight · Featured bout'),
               ('Francesco Ricchi', 'Zeb Vincent', 'Middleweight'),
               ('Brandon Alfano', 'Alex Davis', 'Ironweight'),
               ('Murat Kazgan', 'Israel Rodriguez', 'Welterweight'),
               ('Howard Davis', 'Elvin Brito', 'Lightweight'),
               ('Leo Acanda', 'Justin Walters', 'Middleweight'),
               ('Billy Gonzalez', 'Angelo Colon', 'Featherweight · Prelim'),
               ('Romain Courcier', 'Alex Castro', 'Featherweight · Prelim'),
               ('Rudoleh Cameron', 'Jason DiNunzio', 'Welterweight · Prelim'))),
    'fl-gamebred-13-miami-mayhem': card(
        'fl', 'Gamebred FC 13: Miami Mayhem', '2026-12-11', 'Unlocked Wynwood, Miami, FL',
        ('Gamebred FC official event page', 'https://www.gamebredfc.com/events/miami-mayhem/'),
        sport='Pro Bare-Knuckle MMA', starts_at='2026-12-11T18:30:00-05:00',
        sources=(
            ('Gamebred FC official ticket listing', 'https://www.nitrotickets.com/event/1352/gamebred-fc-miami'),
            ('Miami Mayhem matchup announcements',
             'https://www.mmanews.com/article/gamebred-fc-holobaugh-pena-girtz-quinones-december-11'),
            ('Gamebred 13 lineup and Grand Prix preview',
             'https://www.bthmedia.co.uk/post/gamebred-bareknuckle-mma-13'),
            registry('Gamebred-FC-Miami-Mayhem-The-Semi-Finals:ff4fb2bc-db8d-4f25-a4bb-668ef9963c9b'),
        ),
        note='The ticket listing gives 6:30 p.m. Eastern. The Florida Athletic Commission’s public calendar '
             'does not list this event. Published bout listings disagree on Rami Hamed’s opponent.',
        bouts=(('Luis Peña', 'Kurt Holobaugh', 'Lightweight · Grand Prix semifinal · Main event'),
               ('Brandon Girtz', 'Landon Quiñones', 'Lightweight · Grand Prix semifinal'),
               ('Renan Ferreira', 'Guto Inocente', 'Heavyweight'),
               ('Jordan Heiderman', 'Said Sowma', 'Heavyweight · Grand Prix semifinal'),
               ('Daniel James', 'Tafon Nchukwi', 'Heavyweight · Grand Prix semifinal'),
               ('Sabah Homasi', 'Mike Jones', 'Middleweight'),
               ('Jake Bostwick', 'Zach Juusola', 'Welterweight'),
               ('Jesse Ronson', 'Valdir Araujo', 'Middleweight'),
               ('Alex Caceres', 'Joshua Weems', 'Featherweight'),
               ('Elvin Espinoza', 'Darrell Horcher', 'Lightweight'),
               ('Julian Lane', 'Jordan Christensen', 'Welterweight'))),
    'fl-gamebred-miami-showdown-2027-02-05': card(
        'fl', 'Gamebred FC: Miami Showdown — World Grand Prix Finals', '2027-02-05',
        'Miami, FL (venue TBA)',
        ('Gamebred FC official event page', 'https://www.gamebredfc.com/events/miami-showdown-grand-prix-world-finals/'),
        sport='Pro Bare-Knuckle MMA',
        note='The lightweight and heavyweight finalists will be decided at Miami Mayhem on December 11. '
             'Gamebred has yet to publish the venue, start time, or supporting bouts.'),
    'fl-probox-kissimmee-2026-12-12': dict(card(
        'fl', 'ProBox TV Championship Series: Kissimmee', '2026-12-12',
        'Osceola Heritage Park Events Center, Kissimmee, FL',
        ('Kissimmee event tickets', 'https://www.ticketmaster.com/event/2200656492C72055'),
        sport='Pro Boxing', status='Commission listed', starts_at='2026-12-12T18:00:00-05:00',
        sources=(FLORIDA, ('Updated BoxingScene lineup',
                           'https://www.boxingscene.com/events/hebert-conceicao-sousa-vs-isaias-lucero')),
        bouts=(('Hebert Conceição', 'Isaias Lucero', '10 rounds'),
               ('Ángel Daniel García', 'Frency Fortunato Saya', '10 rounds'),
               ('Malachi Ross', 'Rashid Stevens', '6 rounds'),
               ('Antraveous Ingram', 'Christian Aguirre', '6 rounds')),
        note='Updated after Luis Alberto López and Dominic Valle withdrew.',
    ), source_checked_on='2026-12-10', replace_imported_card=True),
    'fl-trauma-fight-league-6': card(
        'fl', 'Trauma Fight League 6', '2026-12-19', 'Four Smokes BBQ, Tampa, FL',
        ('ISKA event listing', 'https://iskaworldhq.com/events/trauma-fight-league-6-2026-12-19/'),
        sport='Amateur MMA, kickboxing & boxing', status='Sanctioner listed'),
    'fl-miccosukee-fight-night-2': card(
        'fl', 'Fight Night 2 at the Casino', '2027-01-09', 'Miccosukee Casino & Resort, Miami, FL',
        ('Miccosukee Casino & Resort', 'https://miccosukee.com/events/'),
        sport='Amateur MMA & Boxing', status='Venue announced', starts_at='2027-01-09T17:00:00-05:00'),
    'mn-ignite-fights-115': card(
        'mn', 'Ignite Fights 115', '2026-12-12', 'Canterbury Park, Shakopee, MN',
        registry('IGNITE-FIGHTS-115:6f12a152-24d1-4851-a9f6-0d5002ec8465'),
        sport='MMA & Muay Thai', status='Commission listed', starts_at='2026-12-12T13:00:00-06:00',
        sources=(MINNESOTA, ('Explore Minnesota event listing',
                            'https://www.exploreminnesota.com/event/mma-muay-thai-ignite-fights-115/46073')),
        tapology='https://www.tapology.com/fightcenter/events/145454-ignite-fights-115', bouts=IGNITE_115,
        note='Pairings and divisions follow the commission registry. Tapology uses alternate spellings for several fighters.'),
    'mn-lfa-249': card(
        'mn', 'LFA 249', '2027-01-15', 'Mystic Lake Showroom, Prior Lake, MN',
        ('Legacy Fighting Alliance schedule', 'https://www.lfa.com/events/'),
        sport='Pro MMA', status='Commission listed', starts_at='2027-01-15T16:00:00-06:00',
        sources=(MINNESOTA,)),
    'mn-ignite-fights-116': card(
        'mn', 'Ignite Fights 116', '2027-02-27', 'Canterbury Park Expo Center, Shakopee, MN', MINNESOTA,
        sport='MMA & Muay Thai', status='Commission listed', starts_at='2027-02-27T13:00:00-06:00',
        tapology='https://www.tapology.com/fightcenter/events/149621-ignite-fights-116'),
    'mn-throne-mma-2027-03-05': card(
        'mn', 'Throne MMA', '2027-03-05', 'Treasure Island Casino, Welch, MN',
        ('Treasure Island event listing', 'https://www.ticasino.com/events/throne-mma'),
        status='Commission listed', starts_at='2027-03-05T19:00:00-06:00', sources=(MINNESOTA,),
        tapology='https://www.tapology.com/fightcenter/events/150992-throne-mma'),
    'mo-carriage-club-2026-12-09': card(
        'mo', 'Carriage Club Boxing', '2026-12-09', 'Carriage Club, Kansas City, MO',
        (MISSOURI[0], MISSOURI[1] + '#page=2'), sport='Boxing', status='Commission listed',
        starts_at='2026-12-09T19:00:00-06:00',
        tapology='https://www.tapology.com/fightcenter/events/151711-gentlemen-s-fight-night'),
    'mo-fac-37': card(
        'mo', 'Fighting Alliance Championship 37', '2026-12-12', 'Cable Dahmer Arena, Independence, MO',
        ('Fighting Alliance Championship event page', 'https://facmma.com/events'),
        sport='Pro-am MMA', status='Commission listed', starts_at='2026-12-12T19:00:00-06:00',
        sources=((MISSOURI[0], MISSOURI[1] + '#page=3'),
                 registry('FAC-37:82cc7962-0d24-4f92-a658-505e82f7ff30')),
        tapology='https://www.tapology.com/fightcenter/events/149098-fac-37',
        bouts=(('Alfred Walker', 'Muhammad Zwolak', '145 lb championship main event'),
               ('Ira Lukowsky', 'Jonah Andrews', 'Pro MMA · Co-main event'),
               ('Ralph Hernandez', 'Davi Young', 'Pro MMA'),
               ('Micaiah Noel', 'Josh Davis', 'Heavyweight'),
               ('Adam Ammerman', 'Jesse Totten', 'MMA · Featherweight · 3 rounds'),
               ('Ayden Dolt', 'Ethan Huffman', 'Promoter-announced bout')),
        holds=(('Alfred Walker', 'Muhammad Zwolak'), ('Ayden Dolt', 'Ethan Huffman')),
        note='This is the promoter’s posted card. Tapology lists different opponents for Zwolak and Huffman, so those bouts are flagged for review.'),
    'mo-shamrock-fc-2027-01-23': card(
        'mo', 'Shamrock FC', '2027-01-23', 'Ameristar Casino, St. Charles, MO', SHAMROCK,
        status='Commission listed', starts_at='2027-01-23T19:30:00-06:00',
        sources=((MISSOURI[0], MISSOURI[1] + '#page=3'),)),
    'mo-dnb-mma-2027-01-30': card(
        'mo', 'DNB Promotions MMA', '2027-01-30', 'Sunset Hill, MO',
        (MISSOURI[0], MISSOURI[1] + '#page=3'), status='Commission listed',
        starts_at='2027-01-30T18:00:00-06:00'),
    'mo-shamrock-fc-2027-02-20': card(
        'mo', 'Shamrock FC', '2027-02-20', 'Ameristar Casino, Kansas City, MO', SHAMROCK,
        status='Commission listed', starts_at='2027-02-20T19:30:00-06:00',
        sources=((MISSOURI[0], MISSOURI[1] + '#page=4'),)),
    'mo-shamrock-fc-2027-03-27': card(
        'mo', 'Shamrock FC', '2027-03-27', 'Ameristar Casino, St. Charles, MO',
        ('Ameristar official ticket listing', 'https://www.axs.com/events/1712480/shamrock-fc-mixed-martial-arts-tickets'),
        status='Commission listed', starts_at='2027-03-27T19:30:00-05:00',
        sources=((MISSOURI[0], MISSOURI[1] + '#page=4'),)),
    'oh-penguin-city-13': card(
        'oh', 'Live MMA at Penguin City 13', '2026-12-12', 'Penguin City Brewing Company, Youngstown, OH',
        ('Made Men Promotions broadcast bout sheet',
         'https://combatsportsnow.com/event/live-mma-at-penguin-city-brewing-company-13/fight-card'),
        sport='Amateur MMA', status='Commission listed',
        sources=(('Ohio Athletic Commission event calendar',
                  'https://aco.ohio.gov/home/news-and-events/all-news/boxing_events_2026'),
                 ('Made Men Promotions', 'https://www.mademenpromotions.com/')),
        tapology='https://www.tapology.com/fightcenter/events/148282-live-mma-at-penguin-city-13',
        bouts=(('Wes Armstrong', 'Noah Miller', 'Amateur heavyweight title'),
               ('Zavier Banks', 'Marlon Ridley', 'Amateur light heavyweight title'),
               ('Quinton Wright', 'James Zellmer', None),
               ('Kaden Musick', 'Seth Bloor', None),
               ('Dylan Ross', 'Ashton Vargo', None),
               ('George Peña', 'Malk Musleh', None),
               ('Doug McArthur', "Cam'ren Natali", None),
               ('Jaidon Hendrix', 'Crespo Reyes', None),
               ('Elijah Beneda', 'Jerry Batianis', None),
               ('Chad Grabill', 'Joey Janis', None),
               ('Raven King', 'Connor Cutrer', None),
               ('Eric Matzenbach', 'Kody McKinniss', None)),
        note='The commission lists the date and venue. The promoter broadcast card and Tapology agree on these '
             'pairings. Two other listings need opponent confirmation. Published start times differ.'),
    'co-colorado-combat-club-35': card(
        'co', 'Colorado Combat Club 35', '2026-12-18', 'Rodeo Convention Center, Westminster, CO',
        ('Colorado Combat Club ticket listing',
         'https://www.purplepass.com/events/388453-colorado-combat-club-35-dec-18th-2026'),
        sport='Pro-am MMA',
        sources=(('Colorado commission listings in Combat Registry',
                  'https://combatreg.com/events/upcoming/commission/CSBC'),
                 ('Colorado Combat Club announcements', 'https://www.instagram.com/cocombatclub/'),
                 ('Reported promoter bout announcements',
                  'https://fightplan.team/articles/colorado-combat-club-35-mountains-mayhem-and-a-massive-december-18-fight-card')),
        tapology='https://www.tapology.com/fightcenter/events/149096-colorado-combat-club-35',
        bouts=(('Alex Rego', 'Jimi Natividad', 'Professional flyweight MMA'),
               ('Tyree Woolfolk', 'Dalton Quintana', 'Professional flyweight MMA'),
               ('Elijah Peck', 'Bruno Nicoletti', 'Amateur lightweight title')),
        note='These three bouts appear in reported promoter announcements and on Tapology. A public commission '
             'bout sheet was unavailable at the source check.'),
    'nj-cffc-163': card(
        'nj', 'CFFC 163', '2026-12-19', 'Hard Rock Hotel & Casino, Atlantic City, NJ',
        ('Cage Fury official fight card',
         'https://cagefury.squarespace.com/tickets/cage-fury-163-december-19-2026-hard-rock-casino-atlantic-city-mma-fights-show-fan-experience'),
        sport='Pro-am MMA',
        sources=(('New Jersey State Athletic Control Board schedule and results',
                  'https://www.njoag.gov/about/divisions-and-offices/state-athletic-control-board-home/event-schedule/'),),
        tapology='https://www.tapology.com/fightcenter/events/149323-cffc-163',
        bouts=(('Christian Bobe', 'Michael Blockhus', 'Featherweight title'),
               ('Lucas Seibert', 'Greg Fischer', 'Bantamweight title'),
               ('Moshe Aladi', 'Xhelal Lleshi', 'Flyweight title unification'),
               ('Tyler Berger', 'Khetag Morgoev', None),
               ('Eman Hardy', 'Elvin Romero', None),
               ('Kayana La Torre', 'Tayler Kleemoff', None),
               ('Jose Soto', 'Akeem McAfee', None),
               ('Cole Barnard', 'George Lo', None),
               ('Tom Hinz', 'Sebastian Seagraves', None),
               ('Paige Wilcox', 'Amber Medina', None),
               ('Juwan Gonzalez', 'Austin Yalowitz', None),
               ('Joey Milano', 'Edwin Romero', 'NextGen 190 lb title'),
               ('Nika Maisuradze', 'Ronnie Potts', None)),
        note='The Cage Fury card and Tapology agree on these matchups. Cage Fury lists Xhelal Lleshi as Jerry '
             'Lleshi. A public commission bout sheet was unavailable at the source check.'),
    'ga-nfc-195': card(
        'ga', 'NFC 195', '2027-01-22', 'Live! at the Battery Atlanta, Atlanta, GA',
        ('NFC official event listing', 'https://www.freshtix.com/events/nfc-january-22-live-at-the-battery-atlanta'),
        starts_at='2027-01-22T18:00:00-05:00',
        sources=(('NFC promotion calendar', 'https://www.nfcfighting.com/'),
                 ('Georgia commission agendas', 'https://sos.ga.gov/events/board/39'))),
    'pa-247-mma-at-the-venue-9': card(
        'pa', '247 MMA at the Venue 9', '2027-01-30', 'Sunny Days Arena, North Versailles, PA',
        ('247 Fighting Championships official ticket listing',
         'https://www.tixr.com/groups/247fighting/events/247-mma-at-the-venue-9-214677'),
        sport='MMA', starts_at='2027-01-30T19:00:00-05:00',
        sources=(('Sunny Days Arena calendar', 'https://www.sunnydaysarena.com/'),
                 ('Pennsylvania State Athletic Commission calendar',
                  'https://www.pa.gov/content/dam/copapwp-pagov/en/dos/programs/state-athletics/calendar_of_events.pdf')),
        tapology='https://www.tapology.com/fightcenter/events/150259-247-mma-at-the-venue-9',
        bouts=(('Ethan Goss', 'Richie Cantolina', 'Professional MMA main event'),),
        note='The promoter and Tapology both list the headliner. Additional bouts await promoter or commission '
             'confirmation. This listing uses the announced January date.'),
}
