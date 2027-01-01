from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from interview_storage import Interview
from local_interview_store import LocalInterviewStore
from nationwide import DAY, process_one, save_scan
from nationwide_store import NationwideStore, STAFF_PEN_NAMES, worker_article
from regional_editorial import LocalArticles
from weekly_publication import publish_week, week_and_archive


class PublicationBylines(TestCase):
    def setUp(self):
        self.path = Path(self.enterContext(TemporaryDirectory())) / 'stories.db'
        self.store = NationwideStore(self.path, sqlite=True)
        self.store.initialize()
        self.pick = self.enterContext(patch('nationwide_store.choice', side_effect=STAFF_PEN_NAMES))

    def test_preview_and_recap_draw_once_each_and_keep_their_credit_on_corrections(self):
        now = int(datetime(2027, 1, 9, 18, tzinfo=timezone.utc).timestamp())
        slug = 'tx-test-card'
        card = dict(slug=slug, state='tx', category='mma', name='Regional Test',
                    date='2027-01-11', venue='Test Arena', url='https://example.org/card', source='Official card')
        save_scan(self.store, 'test', {slug: card}, now)
        self.enterContext(patch.dict('os.environ', NATIONWIDE_AUTO_PUBLISH='1', OPENAI_API_KEY=''))
        self.enterContext(patch('nationwide.research_briefs', return_value=[]))
        self.enterContext(patch('nationwide.editorial_request', return_value={'lead': 0}))
        with patch('nationwide.public_lineup', return_value=[('Alice Red', 'Bob Blue', 'MMA')]) as lineup:
            self.assertTrue(process_one(self.store, now=now))
            lineup.return_value = [('Alice Red', 'Casey Blue', 'MMA')]
            self.assertTrue(process_one(self.store, now=now + DAY))
        with patch('nationwide.read_results', return_value=None), patch('nationwide.recap_for') as recap:
            for day in (3, 4):
                recap.return_value = dict(title='Results', body=f'Updated result {day}', published_at='2027-01-12')
                self.assertTrue(process_one(self.store, now=now + day * DAY))
        self.assertEqual(self.pick.call_count, 2)
        with self.store.transaction() as db:
            preview = json.loads(db('SELECT story FROM nationwide_cards').fetchone()[0])
            results = json.loads(db('SELECT story FROM nationwide_features').fetchone()[0])
        self.assertIn('Casey Blue', preview['body'])
        self.assertEqual(results['body'], 'Updated result 4')
        self.assertEqual(preview['staff_pen_name'], STAFF_PEN_NAMES[0])
        self.assertEqual(results['staff_pen_name'], STAFF_PEN_NAMES[1])
        self.assertEqual(self.store.articles()[slug]['fight-results'], results)
        self.assertEqual(self.pick.call_count, 2)

    def test_desk_drafts_and_withdrawals_do_not_draw_again(self):
        desk = LocalArticles(self.path)
        for version, action in enumerate(('save', 'publish', 'withdraw', 'publish')):
            desk.write('card', 'story', {'title': f'Headline {version}'}, create=not version,
                       version=version, action=action)
            self.assertEqual(self.pick.call_count, min(version, 1))
        self.assertEqual(desk.public('card')['card']['story']['staff_pen_name'], STAFF_PEN_NAMES[0])
        self.assertEqual(worker_article('card', 'story', '{"staff_pen_name":"Named contributor"}')['staff_pen_name'],
                         'Named contributor')
        self.pick.assert_called_once_with(STAFF_PEN_NAMES)

    def test_interview_credit_survives_reopening_database_and_republication(self):
        store = LocalInterviewStore(self.path, {})
        item = Interview('Alex', 'Joe')
        with store.card('card', write=True) as entries:
            entries[item.storage_pair] = item
            item.publish('2027-01-01')
        store = LocalInterviewStore(self.path, {})
        with store.card('card', write=True) as entries:
            entries[item.storage_pair].publish('2027-01-02')
        _, story = store.publications('card')[0]
        self.assertEqual((story.published_at, story.staff_pen_name), ('2027-01-01', STAFF_PEN_NAMES[0]))
        self.pick.assert_called_once_with(STAFF_PEN_NAMES)

    def test_weekly_edition_revisions_keep_the_first_credit(self):
        now = datetime(2026, 12, 14, 18, tzinfo=timezone.utc)
        self.assertTrue(publish_week(self.store, now))
        with self.store.transaction(write=True) as db:
            db("UPDATE nationwide_rating_weeks SET digest='old revision'")
            summary = json.loads(db('SELECT summary FROM nationwide_weekly').fetchone()[0])
            db('UPDATE nationwide_weekly SET summary=?', (json.dumps(dict(summary, digest='old revision')),))
        self.assertTrue(publish_week(self.store, now + timedelta(minutes=5)))
        issue, _ = week_and_archive(self.store, '2026-12-13')
        self.assertEqual(issue['staff_pen_name'], STAFF_PEN_NAMES[0])
        self.pick.assert_called_once_with(STAFF_PEN_NAMES)
