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
        self.assertGreaterEqual(sum(f['prior'] is not None for f in snapshot['fighters']), 260)
        self.assertTrue(all(f['total'] == f['history_count'] + 1 for f in snapshot['fighters']))
        self.assertNotIn('coverage', issue)
        self.assertEqual(sum(bool(f['rank']) for f in snapshot['fighters']), 219)
        self.assertEqual(sum(f['history_count'] for f in snapshot['fighters']), 1649)
        self.assertEqual(sum(bool(f['history_count']) for f in snapshot['fighters']), 302)
        self.assertEqual(sum(f['sport'] == 'boxing' for f in snapshot['fighters']), 106)
        self.assertEqual(sum(f['prior'] == 0 and not f['history_count'] for f in snapshot['fighters']), 96)
        self.assertEqual({f['name'] for f in snapshot['fighters'] if f['prior'] is None and not f['history_count']},
                         {'Aiden McDaniel', 'Alex Mundell', 'Harvey Mardis', 'Cade Herod'})
        for fighter in snapshot['fighters']:
            self.assertEqual(len(fighter['history']), fighter['total'])
            self.assertEqual(fighter['wins'] + fighter['losses'] + fighter['draws'], fighter['total'])
            for bout in fighter['history'][:-1]:
                self.assertLess(bout['date'], fighter['first_seen'])
                self.assertTrue(bout['url'].startswith('https://'))
        with self.store.transaction() as db:
            self.assertGreater(db('SELECT COUNT(*) FROM nationwide_rating_profiles').fetchone()[0], 400)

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

    def test_private_boxing_updates_never_publish_or_revise_mma_article(self):
        boxing = sheet('fl', sport='boxing', promoter='Orange County Boxing')
        for b in boxing['bouts']:
            b.update(method='Unanimous decision', level='pro')
        mma = sheet('or', promoter='Portland Fights')

        def publish(minute, *cards):
            now = MONDAY + timedelta(minutes=minute)
            self.store.save_research('finish-feed:tx', int(now.timestamp()), dict(sheets=cards, failed=False))
            return publish_week(self.store, now)

        self.assertFalse(publish(0, boxing))
        self.assertEqual(week_and_archive(self.store, '2026-12-20'), (None, []))
        snapshot, _ = public_snapshot(self.store)
        self.assertFalse(snapshot['has_issue'])
        self.assertEqual(len(snapshot['fighters']), 6)
        self.assertEqual(snapshot['promoters'][0]['name'], 'Orange County Boxing')
        self.assertTrue(publish(1, mma, boxing))
        first, archive = week_and_archive(self.store, '2026-12-20')
        self.assertEqual((first['sport'], first['total'], first['states']), ('mma', 3, 1))
        self.assertEqual(archive[0]['rows'], [dict(code='or', rank=1)])
        boxing['bouts'][0].update(winner='Replacement Boxer', method='KO')
        self.assertFalse(publish(2, mma, boxing))
        after, _ = week_and_archive(self.store, '2026-12-20')
        self.assertEqual(after['updated_at'], first['updated_at'])
        self.assertNotIn('Replacement Boxer', json.dumps(after['rows']))
        snapshot, _ = public_snapshot(self.store)
        self.assertIn('Replacement Boxer', [f['name'] for f in snapshot['fighters']])
        self.assertTrue(publish(3, boxing))
        self.assertEqual(week_and_archive(self.store, '2026-12-20'), (None, []))
        snapshot, _ = public_snapshot(self.store)
        self.assertEqual({f['sport'] for f in snapshot['fighters']}, {'boxing'})

    def test_one_download_supplies_individual_results_and_the_record(self):
        card = linked_card()
        card['level'] = 'pro'
        bout = card['bouts'][0]
        past = dict(date='2026-12-05', result='W', opponent_id='registry:abc', opponent='New Opponent',
                    sport='mma', level='pro', url='https://example.org/show')
        def lookup(*, get, **kwargs):
            get('https://combatreg.com' + bout['winner_path'])
            return '1-0-0'

        def dated(*, get, **kwargs):
            get('https://combatreg.com' + bout['winner_path'])
            return [past]

        with patch('rating_research._fetch', return_value=b'snapshot') as fetch, \
                patch('rating_research.lookup_record', side_effect=lookup), \
                patch('rating_research.lookup_history', side_effect=dated):
            self.assertTrue(research_one(self.store, [card], self.stamp))
            fetch.assert_called_once()
        row = self.apply(card)
        self.assertEqual(row['winner_record'], '1-0-0')
        self.assertEqual(row['winner_evidence']['bouts'], [past])

    def test_secondary_opponents_do_not_get_public_rows_or_create_further_jobs(self):
        from competition import rate_week
        from rating_research import enroll_profiles, refresh_one, profile_updates
        card = linked_card()
        card['level'] = 'pro'
        card['bouts'] = card['bouts'][:1]
        bout = card['bouts'][0]
        prior = dict(date='2026-10-05', result='W', opponent_id='registry:1111111111111111',
                     opponent='Another Fighter', opponent_path='/fighters/Another-Fighter:1111111111111111',
                     sport='mma', level='pro', url='https://example.org/early')
        bout['winner_evidence'] = dict(url='https://example.org/tx', bouts=[prior])
        bout['loser_record'] = '0-0-0'
        _, first = rate_week([card])
        with self.store.transaction(write=True) as db:
            enroll_profiles(db, first['fighters'], self.stamp)
            self.assertEqual(db('SELECT count(*) FROM nationwide_rating_profiles').fetchone()[0], 3)
        later = dict(prior, date='2026-12-22', opponent='Next Opponent', opponent_id='registry:2222222222222222',
                     opponent_path='/fighters/Next-Opponent:2222222222222222')
        now = self.stamp + 3600
        with patch('rating_research.lookup_history', return_value=[later]) as parser:
            self.assertTrue(refresh_one(self.store, now, '2026-12-28'))
            self.assertFalse(refresh_one(self.store, now + 30, '2026-12-28'))
            parser.assert_called_once()
        with self.store.transaction() as db:
            self.assertEqual(profile_updates(db, '2026-12-20'), {})
            updates = profile_updates(db, '2026-12-27')
        _, changed = rate_week([sheet('ca', date='2026-12-24')], first, updates)
        ident = 'mma/pro/' + bout['winner_id']
        self.assertGreater(changed['fighters'][ident]['rating'], first['fighters'][ident]['rating'])
        self.assertNotIn('mma/pro/' + prior['opponent_id'], changed['fighters'])
        with self.store.transaction(write=True) as db:
            enroll_profiles(db, changed['fighters'], now+60)
            self.assertEqual(db('SELECT count(*) FROM nationwide_rating_profiles').fetchone()[0], 3)

    def test_monthly_tapology_refresh_is_idempotent_and_excludes_known_fights(self):
        from rating_research import enroll_profiles, refresh_one, profile_updates, MONTH
        item = dict(name='New Opponent', profile='tapology:123', sport='boxing', level='pro',
                    tap_url='https://www.tapology.com/fightcenter/fighters/123-new-opponent',
                    history=[dict(date='2026-12-15')], history_count=0, prior=0)
        with self.store.transaction(write=True) as db:
            enroll_profiles(db, {'boxing/pro/tapology:123': item}, self.stamp)
        now = self.stamp + MONTH
        with patch('finish_tapology.lookup_tapology', return_value=[dict(date='2026-12-15'),
                   dict(date='2027-01-02'), dict(date='2027-01-18')]) as reader:
            self.assertFalse(refresh_one(self.store, now - 1, '2027-01-18'))
            self.assertTrue(refresh_one(self.store, now, '2027-01-18'))
            self.assertFalse(refresh_one(self.store, now + 1, '2027-01-18'))
            reader.assert_called_once()
        with self.store.transaction() as db:
            evidence, = profile_updates(db, '2027-01-17').values()
            self.assertEqual(evidence['bouts'], [dict(date='2027-01-02')])
