"""Public sources and review method for each Regional pilot state."""

from dataclasses import dataclass


@dataclass(frozen=True)
class StateSources:
    name: str
    zone: str
    authority: tuple[tuple[str, str], ...]
    promoters: tuple[tuple[str, str], ...]
    review: str


REGIONAL_SOURCES = {
    'ca': StateSources('California', 'America/Los_Angeles', (
        ('California State Athletic Commission events', 'https://www.dca.ca.gov/csac/events/index.shtml'),
        ('CAMO amateur MMA calendar and cards', 'https://camomma.org/events'),
    ), (
        ('559 Fights', 'https://www.559fights.com/'),
        ('FXC', 'https://fxc.show/'),
        ('Fight Club OC', 'https://socafights.com/'),
    ), 'CAMO and USA Boxing imports. Review the commission schedule and promoters for professional bouts.'),
    'nv': StateSources('Nevada', 'America/Los_Angeles', (
        ('Nevada Athletic Commission event calendars', 'https://www.boxing.nv.gov/events/events-schedule/'),
    ), (
        ('Legacy Fighting Alliance', 'https://www.lfa.com/events/'),
        ('Tuff-N-Uff', 'https://www.tuffnuff.com/'),
        ('World Fighting Championships', 'https://www.wfcfights.com/events'),
    ), 'Commission iCalendar and USA Boxing imports. Confirm named bouts with the promoter or a bout sheet.'),
    'or': StateSources('Oregon', 'America/Los_Angeles', (
        ('Oregon State Athletic Commission results', 'https://www.oregon.gov/osp/programs/osac/pages/eventresults.aspx'),
        ('Oregon State Athletic Commission promoters', 'https://www.oregon.gov/osp/programs/osac/pages/promoters.aspx'),
    ), (
        ('Full Contact Fighting Federation', 'https://thefcff.com/'),
        ('Roseland Theater', 'https://roselandpdx.com/events/'),
    ), 'USA Boxing import. Review venue dates and registry bout cards for MMA.'),
    'wa': StateSources('Washington', 'America/Los_Angeles', (
        ('Washington Department of Licensing events', 'https://dol.wa.gov/professional-licenses/amateur-mixed-martial-arts-sanctioning-organization/upcoming-combative-sports-events'),
        ('Washington amateur MMA sanctioners', 'https://dol.wa.gov/professional-licenses/amateur-mixed-martial-arts-sanctioning-organization/holding-combative-sports-events/amateur-mixed-martial-arts-events'),
    ), (
        ('Combat Games', 'https://www.coga.tv/events'),
        ('World Fighting Championships', 'https://www.wfcfights.com/events'),
        ('Spokane Tribe Resort & Casino', 'https://spokanetribecasino.com/entertainment/'),
    ), 'USA Boxing import. Check state, tribal or recognized amateur authority for each venue and level.'),
    'id': StateSources('Idaho', 'America/Boise', (
        ('Idaho Athletic Commission sanctioned events', 'https://dopl.idaho.gov/mec-category/athletic-commission/'),
    ), (
        ('Front Street Fights', 'https://idahocentralarena.com/front-street-fights/'),
        ('King of the Cage', 'https://www.kingofthecage.com/'),
        ('Fierce Fighting Championship', 'https://www.fiercefightingchampionship.com/event-calendar'),
    ), 'USA Boxing import. Check Idaho’s event notices and the applicable tribal authority for tribal venues.'),
    'ut': StateSources('Utah', 'America/Denver', (
        ('Pete Suazo Utah Athletic Commission', 'https://community.utah.gov/psuac/'),
    ), (
        ('Fierce Fighting Championship', 'https://www.fiercefightingchampionship.com/event-calendar'),
        ('Crown Fighting Championships', 'https://www.crownfc.net/events'),
    ), 'USA Boxing import. Review the commission’s dated calendar PDF and current promoter bout lists.'),
    'az': StateSources('Arizona', 'America/Phoenix', (
        ('Arizona Department of Gaming calendar', 'https://gaming.az.gov/about/calendar'),
        ('Arizona Boxing and MMA Commission agendas', 'https://gaming.az.gov/boxing-mma/meetings-minutes'),
    ), (
        ('Rage in the Cage', 'https://www.rageinthecage.com/'),
    ), 'USA Boxing import. Compare state or tribal jurisdiction with the current promoter card.'),
    'tx': StateSources('Texas', 'America/Chicago', (
        ('Texas Department of Licensing and Regulation events', 'https://www.tdlr.texas.gov/sports/events/schedule/'),
        ('Texas combative sports listings in Combat Registry', 'https://combatreg.com/events/upcoming/commission/TBWP'),
    ), (
        ('Fury FC', 'https://www.furyfc.tv/events'),
        ('Peak Fighting Championship', 'https://www.peakfighting.com/'),
        ('Elevate Fighting Championship', 'https://elevate-fc.tv/'),
    ), 'USA Boxing import. Review the TDLR schedule, commission registry entries and promoter announcements.'),
    'fl': StateSources('Florida', 'America/New_York', (
        ('Florida Athletic Commission professional calendar', 'https://www2.myfloridalicense.com/athletic-commission/commission-upcoming-events-professional/'),
        ('Florida Athletic Commission and amateur sanctioner guidance', 'https://www2.myfloridalicense.com/athletic-commission/'),
    ), (
        ('Combat Night', 'https://www.combatnight.com/'),
        ('Gamebred Fighting Championship schedule', 'https://www.gamebredfc.com/events/'),
        ('Gamebred Fighting Championship tickets', 'https://nitrotickets.com/gamebred'),
        ('ISKA sanctioner event listings', 'https://iskaworldhq.com/events/'),
        ('BoxLab Promotions', 'https://www.boxlabpromotions.com/new-events-1'),
    ), 'USA Boxing import. Review the commission calendar, promoter schedules, amateur sanctioners and tribal venues.'),
    'mn': StateSources('Minnesota', 'America/Chicago', (
        ('Minnesota Office of Combative Sports calendar', 'https://www.dli.mn.gov/our-areas-service/combative-sports/calendar-combative-sports-events'),
    ), (
        ('Legacy Fighting Alliance', 'https://www.lfa.com/events/'),
        ('Canterbury Park', 'https://www.canterburypark.com/events/'),
        ('Treasure Island Resort & Casino', 'https://www.ticasino.com/events/'),
    ), 'USA Boxing import. Review the commission’s monthly event tables and distinguish weigh-ins from cards.'),
    'mo': StateSources('Missouri', 'America/Chicago', (
        ('Missouri Office of Athletics schedule PDF', 'https://pr.mo.gov/boards/athletics/Calendar.pdf'),
    ), (
        ('Fighting Alliance Championship', 'https://facmma.com/events'),
        ('Shamrock Fighting Championships', 'https://shamrockfightingchampionships.com/'),
    ), 'USA Boxing import. Reconcile the dated state PDF with the venue and promoter, then check the lineup.'),
    'nj': StateSources('New Jersey', 'America/New_York', (
        ('New Jersey State Athletic Control Board schedule and results',
         'https://www.njoag.gov/about/divisions-and-offices/state-athletic-control-board-home/event-schedule/'),
    ), (
        ('Cage Fury Fighting Championships', 'https://cffc.tv/'),
    ), 'Check the board schedule and the latest promoter bout card. Cross-check pairings against Tapology.'),
    'oh': StateSources('Ohio', 'America/New_York', (
        ('Ohio Athletic Commission events', 'https://aco.ohio.gov/home/news-and-events/all-news/boxing_events_2026'),
    ), (
        ('Made Men Promotions', 'https://www.mademenpromotions.com/'),
        ('Caged Thunder', 'https://cagedthundermma.com/upcoming-fights/'),
        ('Legends Fight Series', 'https://legendsfightseries.com/'),
        ('Ego Combat', 'https://www.tickettailor.com/events/egocombat'),
    ), 'Check the commission schedule, promoter and broadcast bout cards, and Tapology.'),
    'pa': StateSources('Pennsylvania', 'America/New_York', (
        ('Pennsylvania State Athletic Commission calendar',
         'https://www.pa.gov/content/dam/copapwp-pagov/en/dos/programs/state-athletics/calendar_of_events.pdf'),
    ), (
        ('247 Fighting Championships', 'https://www.247fighting.com/'),
        ('Sunny Days Arena', 'https://www.sunnydaysarena.com/'),
    ), 'Verify the current date and venue. Review the promoter card and cross-check each matchup against Tapology.'),
    'co': StateSources('Colorado', 'America/Denver', (
        ('Colorado Combative Sports Commission in Combat Registry',
         'https://combatreg.com/events/upcoming/commission/CSBC'),
    ), (
        ('Colorado Combat Club', 'https://www.instagram.com/cocombatclub/'),
        ('Sparta Sports and Entertainment', 'https://www.spartase.com/upcoming-events'),
    ), 'Check the commission registry and the promoter lineup. Cross-check the dates and exact opponents against Tapology.'),
    'ga': StateSources('Georgia', 'America/New_York', (
        ('Georgia Athletic and Entertainment Commission', 'https://sos.ga.gov/georgia-athletic-and-entertainment-commission'),
        ('Georgia commission agendas', 'https://sos.ga.gov/events/board/39'),
    ), (
        ('National Fighting Championship', 'https://www.nfcfighting.com/'),
    ), 'Check event permits in the commission agendas, then compare the promoter bout card with Tapology.'),
}

REGIONAL_STATES = {code: entry.name for code, entry in REGIONAL_SOURCES.items()}
TAPOLOGY = ('Tapology FightCenter', 'https://www.tapology.com/fightcenter')
