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
        ('ISKA sanctioner event listings', 'https://iskaworldhq.com/events/'),
        ('BoxLab Promotions', 'https://www.boxlabpromotions.com/new-events-1'),
    ), 'USA Boxing import. Review professional listings, the applicable amateur sanctioner and tribal venues.'),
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
}

REGIONAL_STATES = {code: entry.name for code, entry in REGIONAL_SOURCES.items()}
TAPOLOGY = ('Tapology FightCenter', 'https://www.tapology.com/fightcenter')
