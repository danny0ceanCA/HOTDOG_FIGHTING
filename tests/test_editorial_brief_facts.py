from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from nationwide import DAY, NationwideStore, article_for, process_one, profile_for, research_briefs, save_scan


class EditorialBriefFactsTests(TestCase):
    card = dict(name='Regional Test 19', date='2027-01-03', state='tx', category='mma', venue='Test Arena',
                url='https://example.org/events/19', source='Official card')
    profile = 'https://example.org/fighters/alice'
    bouts = [('Alice Red', 'Bob Blue', 'MMA')]
    stamp = 1796878800
    published = '2026-12-10T22:00:00+00:00'
    detail = 'Alice Red trains at Harbor Boxing Club in Austin.'
    event = ('<h1>Regional Test 19</h1>'
             '<p><a href="/fighters/alice">Alice Red</a> vs. Bob Blue</p>')

    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.store = NationwideStore(Path(folder) / 'local.db', sqlite=True)
        self.store.initialize()
        self.pages = {self.card['url']: self.event, self.profile: f'<h1>Alice Red</h1><p>{self.detail}</p>'}
        self.fetch = self.enterContext(patch('nationwide.fetch_source', side_effect=self.read_page))
        self.model = self.enterContext(patch('nationwide.editorial_request', return_value=None))

    def read_page(self, url, domains):
        self.assertIn('example.org', domains)
        return url, self.pages[url]

    def brief(self, url):
        return {'Alice Red': ('Private gym note.\n\nInterview leads:\nPrivate question?'
                              f'\n\nSources checked 2026-12-10:\n{url}')}

    def test_verified_profile_uses_only_official_words_and_survives_refresh(self):
        submitted = self.brief(self.profile)
        facts = research_briefs(self.store, self.card, self.bouts, submitted, self.stamp, search_missing=False)
        self.assertEqual(self.fetch.call_count, 2)
        self.assertEqual(facts, [('Alice Red', self.detail, self.profile, ['Alice Red', 'Bob Blue'])])
        cached = research_briefs(self.store, self.card, self.bouts, submitted, self.stamp + DAY,
                                 search_missing=False)
        self.assertEqual(self.fetch.call_count, 2)
        self.assertEqual(profile_for(self.store, self.card, self.bouts, submitted, cached), cached[0])
        self.model.assert_not_called()
        preview = article_for(self.card, self.bouts, self.published, lead=0, research=cached)
        self.assertIn(self.detail, preview['body'])
        self.assertNotIn('Private', str(preview))
        self.assertIn(('Fighter background source', self.profile), preview['sources'])
        refreshed = article_for(self.card, self.bouts, self.published, lead=0, research=[preview['public_fact']])
        self.assertEqual(refreshed, preview)
        changed = article_for(self.card, [('Alice Red', 'New Opponent', '')], self.published,
                              lead=0, research=cached)
        self.assertNotIn('public_fact', changed)
        self.assertNotIn(self.detail, changed['body'])

    def test_event_citation_and_separate_search_exclude_private_content(self):
        self.pages[self.card['url']] += f'<p>{self.detail}</p>'
        facts = research_briefs(self.store, self.card, self.bouts, self.brief(self.card['url']), self.stamp)
        self.assertEqual(facts[0][1:3], (self.detail, self.card['url']))
        self.model.assert_called_once()
        self.assertNotIn('Private', str(self.model.call_args))
        self.assertEqual(list(self.model.call_args.args[3]['matchups']), ['Bob Blue'])

    def test_live_worker_uses_public_detail_and_never_forwards_private_notes(self):
        save_scan(self.store, 'fixture', {'test-event': self.card}, self.stamp)
        desk = Mock()
        desk.briefs.return_value = {**self.brief(self.profile), 'Bob Blue': 'Private notes for Bob.'}
        with patch.dict('os.environ', {'NATIONWIDE_AUTO_PUBLISH': '1'}), \
                patch('nationwide.public_lineup', return_value=self.bouts):
            process_one(self.store, now=self.stamp, briefs=desk)
        preview = self.store.articles('test-event')['test-event']['regional-card-preview']
        self.assertIn(self.detail, preview['body'])
        self.assertNotIn('Private', str(preview))
        self.assertNotIn('Private', str(self.model.call_args_list))
        self.model.assert_called_once()

    def test_direct_submission_cannot_select_an_arbitrary_network_target(self):
        for url in ['https://example.org.private.org/other', 'https://127.0.0.1/api',
                    'https://example.org/other', 'https://example.org/fighters/alice?secret=test']:
            with self.subTest(url=url):
                facts = research_briefs(self.store, self.card, self.bouts, self.brief(url),
                                        self.stamp, search_missing=False)
                self.assertEqual(facts, [])
        self.assertTrue(all(call.args[0] == self.card['url'] for call in self.fetch.call_args_list))

    def test_mismatched_card_opponent_profile_and_sensitive_or_hidden_details_are_ignored(self):
        for i, (event, profile) in enumerate((
                (self.event.replace('Test 19', 'Test 190'), self.pages[self.profile]),
                (self.event.replace('vs. Bob Blue', 'vs. Another Fighter. Bob Blue vs. Other Red'), self.pages[self.profile]),
                (self.event, f'<h1>Another Fighter</h1><p>{self.detail}</p>'),
                (self.event, f'<h1>Alice Red</h1><footer><p>{self.detail}</p></footer>'),
                (self.event, '<h1>Alice Red</h1><p>Alice Red won the regional tournament after a knee injury.</p>'),
                (self.event, '<h1>Alice Red</h1><p>Alice Red won the junior title at age 14.</p>'))):
            with self.subTest(i=i):
                self.pages.update({self.card['url']: event, self.profile: profile})
                facts = research_briefs(self.store, self.card, self.bouts, self.brief(self.profile),
                                        self.stamp + 8 * DAY * i, search_missing=False)
                self.assertEqual(facts, [])
        self.model.assert_not_called()
