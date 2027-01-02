from unittest import TestCase

from northwest_cards import CARDS
from regional_event_aliases import ALIASES_BY_EVENT, REGIONAL_EVENT_ALIASES, REVIEWED_2027_01_01


# Public event URL to retain, followed by the other live URLs in the review.
REVIEWED_SHOWS = (
    ('mma-559-fights-130-mun6f9ok',
     'ca-event-ed0760480251c06fee'),
    ('mma-fxc-mma-mw5k3ndt',
     'registry-b2f82666-062f-47e0-a071-89a1cb798f93'),
    ('mma-a1-combat-prospect-series-4-mxfb31kn',
     'ca-tkotix-c8df67f5e7e7f4eae7'),
    ('mma-fxc-mma-mw5jtd29',
     'registry-ee862a0c-93be-48fc-9fae-052017b8df22'),
    ('mma-559-fights-130-l1932',
     'registry-3bd08346-7dee-4574-9e4f-2e5b3da954df'),
    ('mma-zhong-luo-cage-fight-series-l1933',
     'ca-tkotix-62beb886644f9ca687'),
    ('registry-3f0d5304-5504-4733-9368-a4c78d0f4cd8',
     'in-tkotix-51de95a35ebd366d64'),
    ('registry-abfac81f-0b49-4090-8601-fc35b44bf501',
     'mo-event-7803a50f1d4b66f184'),
    ('registry-f2221833-0b0e-46f1-b441-e2e73d0eee00',
     'nd-event-2e876b3f2e8a085ed4'),
    ('nj-brick-city-fight-night-8',
     'nj-commission-14425d64c3a21a55e5'),
    ('tx-fury-fc-127',
     'tx-commission-mma-9add5ac3b012b53dc0'),
    ('registry-48177c37-6fab-4613-88dc-d371d5d7f6e0',
     'tx-commission-mma-a55f42d5e80da4ddfa'),
    ('tx-peak-fighting-56',
     'tx-commission-mma-d3bc5e11f1449b776b',
     'tx-commission-mma-8b46c50bdf15a7b74a'),
    ('registry-2fe0ed49-ad0b-400f-b743-845724236346',
     'registry-fcbcdc07-53d3-4dbe-b9af-3a98e9b8298e',
     'tx-commission-mma-21181ce6c42e39c260',
     'tx-commission-mma-ccd1f9fcbf0e41a0c6'),
    ('registry-8099e1b7-a0b4-49e3-8105-a2c8b3abd328',
     'tx-fury-amateur-series-63',
     'tx-commission-mma-18b9ccc8b6e75750f6'),
    ('registry-29663d7c-4613-4eb7-a7fc-adb1402e9cb5',
     'tx-event-9037d0dc5dcb78258d'),
    ('registry-4b6c5fff-e6e3-4565-8193-1a70e2476cf5',
     'ut-fierce-fc-56'),
    ('registry-19558c30-5624-43c5-acd3-ed6ac36ceff9',
     'wa-tfl-mma-11'),
    ('wa-coga-96',
     'wa-event-4b73b5fcd1aebc7217'),
    ('registry-83468c32-2b99-429a-ab8c-f47129ef8f2a',
     'wi-commission-a4e676bdb013386779'),
    ('registry-a58bee4b-7f52-473b-a489-9f963cd1093f',
     'wi-commission-551335d83ffec9bb52'),
    ('fl-boxlab-project-series-2026-12-10',
     'fl-commission-bbfd9865e03d8b353f'),
    ('fl-gamebred-13-miami-mayhem',
     'fl-commission-993534909335adb940'),
    ('fl-bkfc-97-hollywood',
     'fl-commission-25b0c4abf552ead367'),
    ('fl-iba-bare-knuckle-7',
     'fl-commission-bd6accdfb8ae31dd1e'),
    ('nv-lfa-248',
     'nv-event-5dc6b67084831e7e30'),
)


class ReviewedAliasesTests(TestCase):
    def test_all_reviewed_listings_point_to_the_selected_show(self):
        expected = {alias: primary for primary, *aliases in REVIEWED_SHOWS for alias in aliases}
        self.assertEqual((len(expected), len(set(expected.values()))), (30, 26))
        self.assertEqual(REVIEWED_2027_01_01, expected)
        for alias, primary in expected.items():
            with self.subTest(alias=alias):
                self.assertEqual(REGIONAL_EVENT_ALIASES[alias], primary)
                self.assertIn(alias, ALIASES_BY_EVENT[primary])

    def test_legacy_links_do_not_require_a_second_redirect(self):
        self.assertTrue(REGIONAL_EVENT_ALIASES.keys().isdisjoint(REGIONAL_EVENT_ALIASES.values()))
        self.assertEqual(REGIONAL_EVENT_ALIASES['ut-event-5910a20286b3695376'],
                         'registry-4b6c5fff-e6e3-4565-8193-1a70e2476cf5')
        self.assertIn('registry-399dcc25-39ab-44ee-baba-4e1d02354e5e',
                      ALIASES_BY_EVENT['mma-559-fights-130-mun6f9ok'])

    def test_coga_96_uses_the_promoter_date_on_the_established_page(self):
        card = CARDS[REGIONAL_EVENT_ALIASES['wa-event-4b73b5fcd1aebc7217']]
        self.assertEqual((card['title'], card['date']), ('COGA 96', '2027-02-27'))
        self.assertEqual(card['official_url'], 'https://www.coga.tv/events/coga-95-l5rbm')
