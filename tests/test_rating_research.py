from copy import deepcopy
from datetime import timedelta
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from nationwide_store import NationwideStore
from rating_research import apply_records, research_one
from rating_store import public_snapshot
from test_monday_finish import MONDAY, sheet
from weekly_publication import (FIRST_WEEK, _competition_cards, check_fighter_history,
                                publish_week, week_and_archive)


def linked_card():
    card = sheet(promoter='Texas Fights')
    card['bouts'][0].update(winner_id='registry:1234567890abcdef', winner_path='/fighters/Lee:1234567890ABCDEF',
                            loser_id='registry:1234567890aaaaaa', loser_path='/fighters/Price:1234567890AAAAAA')
    return card


class EvidenceTests(TestCase):
    def setUp(self):
        folder = Path(self.enterContext(TemporaryDirectory()))
        self.store = NationwideStore(folder/'test.db', sqlite=True)
        self.store.initialize()
        self.stamp = int(MONDAY.timestamp())

    def apply(self, card):
        with self.store.transaction() as db:
            return apply_records(db, [deepcopy(card)])[0]['bouts'][0]

    def test_unclassified_requires_both_levels_but_not_both_records(self):
        card = linked_card()
        with patch('rating_research.lookup_classified', side_effect=[('pro', None), ('pro', '4-0-0')]):
            self.assertTrue(research_one(self.store, [card], self.stamp))
            self.assertNotIn('level', self.apply(card))
            self.assertTrue(research_one(self.store, [card], self.stamp+15))
        result = self.apply(card)
        self.assertEqual(result['level'], 'pro')
        self.assertNotIn('winner_record', result)
        self.assertEqual(result['loser_record'], '4-0-0')
        self.assertTrue(result['loser_record_url'].endswith(card['bouts'][0]['loser_path']))
        self.assertNotIn('level', self.apply(dict(card, date='2026-12-20')))
        card['bouts'][0]['winner'] = 'Other Name'
        self.assertNotIn('level', self.apply(card))

    def test_disagreeing_levels_do_not_supply_a_record(self):
        card = linked_card()
        with patch('rating_research.lookup_classified', side_effect=[('pro', '4-0-0'), ('amateur', '0-0-0')]):
            for n in range(2):
                self.assertTrue(research_one(self.store, [card], self.stamp+n))
        self.assertEqual(self.apply(card), card['bouts'][0])

    def test_missing_history_is_retried_once_and_never_inferred(self):
        card = linked_card()
        card['level'] = 'pro'
        card['bouts'][0]['loser_record'] = '0-0-0'
        with patch('rating_research.lookup_record', return_value=None) as lookup:
            for offset, worked in [(0, True), (21599, False), (21600, True), (86400, False)]:
                self.assertEqual(research_one(self.store, [card], self.stamp+offset), worked)
            self.assertEqual(lookup.call_count, 2)
        self.assertEqual(self.apply(card), card['bouts'][0])

    def test_commission_outcome_keeps_reversed_profile_links_and_pre_fight_evidence(self):
        card = linked_card()
        ruling = sheet(slug='', authority='commission', url='https://example.org/official')
        ruling['bouts'][0].update(winner='tx Price', loser='tx Lee', method='Decision', level='pro')
        self.store.save_research('finish-feed:tx', self.stamp, dict(sheets=[card, ruling], failed=False))
        with patch('rating_research.lookup_record', return_value='5-1-0') as lookup:
            self.assertTrue(check_fighter_history(self.store, MONDAY))
            self.assertEqual(lookup.call_args.kwargs['name'], 'tx Price')
        with self.store.transaction() as db:
            result, = _competition_cards(db, MONDAY.date() - timedelta(days=1))
        self.assertEqual(result['promoter'], 'Texas Fights')
        bout = result['bouts'][0]
        self.assertEqual(bout['winner_id'], card['bouts'][0]['loser_id'])
        self.assertEqual((bout['winner_record'], bout['method']), ('5-1-0', 'Decision'))

    def test_replaces_legacy_edition_in_place_once(self):
        first = FIRST_WEEK.isoformat()
        published = '2026-12-14T09:01:00-08:00'
        old = json.dumps(dict(rows=[dict(code='wi', rank=1)], published_at=published))
        with self.store.transaction(write=True) as db:
            db('INSERT INTO nationwide_weekly(week_end,checked,summary,edition) VALUES (?,?,?,?)',
               (first, self.stamp - 600000, old, old))
        now = MONDAY - timedelta(days=1)
        self.assertTrue(publish_week(self.store, now))
        self.assertFalse(publish_week(self.store, now + timedelta(minutes=1)))
        issue, archive = week_and_archive(self.store, first)
        self.assertEqual(len(archive), 1)
        self.assertEqual(issue['published_at'], published)
        self.assertEqual(issue['rows'][0]['code'], 'or')
        self.assertEqual(archive[0]['rows'][0]['code'], 'or')
        snapshot, weeks = public_snapshot(self.store)
        self.assertEqual(weeks, [first])
        self.assertEqual((len(snapshot['fighters']), len(snapshot['promoters'])), (402, 21))
        self.assertEqual(sum(f['prior'] is not None for f in snapshot['fighters']), 252)
        self.assertTrue(all(f['total'] == 1 and f['provisional'] for f in snapshot['fighters']))

    def test_small_show_counts_and_withdrawal_removes_only_current_data(self):
        self.assertTrue(publish_week(self.store, MONDAY - timedelta(days=1)))
        card = linked_card()
        card['bouts'] = card['bouts'][:1]
        self.store.save_research('finish-feed:tx', self.stamp, dict(sheets=[card], failed=False))
        self.assertFalse(publish_week(self.store, MONDAY))
        snapshot, weeks = public_snapshot(self.store)
        self.assertEqual(len(snapshot['fighters']), 404)
        self.assertFalse(snapshot['has_issue'])
        self.store.save_research('finish-feed:tx', self.stamp + 1, dict(sheets=[], failed=False))
        self.assertFalse(publish_week(self.store, MONDAY + timedelta(minutes=1)))
        snapshot, weeks = public_snapshot(self.store)
        self.assertEqual(len(snapshot['fighters']), 402)
        self.assertEqual(weeks, [FIRST_WEEK.isoformat()])
