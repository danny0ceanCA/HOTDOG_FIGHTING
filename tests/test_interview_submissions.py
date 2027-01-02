from datetime import datetime, timedelta
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import Mock, patch

from bs4 import BeautifulSoup

from amateur_coverage import COVERAGE
from fighter_brief_api import register_fighter_brief_api
from interview_articles import process_articles, write_feature
from interview_preview import create_preview_app, interview_article_key
from interview_submission_api import submitted_interview
from local_interview_store import LocalInterviewStore


class InterviewSubmissionTests(TestCase):
    aiden = 'a' * 43
    other = 'b' * 43
    summary = ('The guest described adding a round of footwork after every session, adjusting his pace in the last '
               'month of camp, and using shorter combinations to leave space for a clean exit.')
    endpoint = '/api/interview-articles'

    def setUp(self):
        folder = Path(self.enterContext(TemporaryDirectory()))
        self.private = folder / 'desk.db'
        keys = {name: sha256(key.encode()).hexdigest() for name, key in [('aiden-dot', self.aiden), ('other', self.other)]}

        def register(*args, **kwargs):
            return register_fighter_brief_api(*args, article_writer_ready=True)

        with patch.dict('os.environ', {'HOTDOG_BRIEFS_API_KEY_HASHES': json.dumps(keys)}), \
                patch('interview_preview.register_fighter_brief_api', side_effect=register):
            self.client = create_preview_app(folder / 'news.db', local_interview_db=self.private).test_client()

    def test_only_aiden_queues_an_on_record_interview_and_retries_do_not_duplicate_it(self):
        payload = dict(event='battle-at-the-hive-5', submission_id='camp-1', guest='Guest Fighter',
                       role='Fighter', summary=self.summary, on_record=True)
        self.assertEqual(self.client.post(self.endpoint, json=payload).status_code, 401)
        self.assertEqual(self.client.post(self.endpoint, json=payload,
                                          headers={'Authorization': 'Bearer ' + self.other}).status_code, 403)
        headers = {'Authorization': 'Bearer ' + self.aiden}
        self.assertEqual(self.client.post(self.endpoint, json=dict(payload, on_record=False), headers=headers).status_code, 422)
        self.assertEqual(self.client.post(self.endpoint, json=payload, headers=headers).status_code, 201)
        self.assertEqual(self.client.post(self.endpoint, json=payload, headers=headers).status_code, 200)
        self.assertEqual(self.client.post(self.endpoint, json=dict(payload, guest='Someone Else'), headers=headers).status_code, 409)
        store = LocalInterviewStore(self.private, COVERAGE)
        with store.card(payload['event']) as entries:
            item, = entries.values()
            self.assertEqual(item.source_summary, self.summary)
            self.assertEqual(item.article_state, 'queued')
            self.assertEqual(datetime.fromisoformat(item.publish_after) - datetime.fromisoformat(item.article_run_after),
                             timedelta(hours=1))
        self.assertEqual(store.publications(payload['event']), [])

    def test_dry_run_returns_payload_example_and_validates_without_queueing(self):
        endpoint = self.endpoint + '/test'
        headers = {'Authorization': 'Bearer ' + self.aiden}
        self.assertEqual(self.client.post(endpoint, json={}).status_code, 401)
        self.assertEqual(self.client.post(endpoint, json={},
                                          headers={'Authorization': 'Bearer ' + self.other}).status_code, 403)
        sample = self.client.post(endpoint, json={}, headers=headers)
        self.assertEqual(sample.status_code, 200)
        self.assertEqual(sample.json['submission_endpoint'], self.endpoint)
        self.assertTrue(sample.json['valid'])
        self.assertTrue(sample.json['test_only'])
        self.assertFalse(sample.json['queued'])
        self.assertFalse(sample.json['published'])
        payload = dict(sample.json['example_payload'], event='battle-at-the-hive-5')
        del payload['sport']
        event_test = self.client.post(endpoint, json=payload, headers=headers)
        self.assertEqual(event_test.status_code, 200)
        self.assertEqual(event_test.json['event'], payload['event'])
        self.assertEqual(event_test.json['sport'], 'mma')
        self.assertEqual(self.client.post(endpoint, json=dict(payload, on_record=False), headers=headers).status_code, 422)
        store = LocalInterviewStore(self.private, COVERAGE)
        self.assertEqual(store.desk_interviews(), [])
        self.assertEqual(self.client.post(self.endpoint, json=payload, headers=headers).status_code, 201)

    def test_event_transcript_publishes_only_the_article_and_verified_guest_quote(self):
        slug = 'battle-at-the-hive-5'
        quote = 'The footwork made my exits cleaner'
        payload = dict(event=slug, submission_id='labeled-1', guest='Guest Fighter', on_record=True,
                       transcript=[{'speaker': 'guest', 'text': f'{quote}. {self.summary}'},
                                   {'speaker': 'interviewer', 'text': 'Private interview question'}])
        headers = {'Authorization': 'Bearer ' + self.aiden}
        response = self.client.post(self.endpoint, json=payload, headers=headers)
        self.assertEqual(response.status_code, 201)
        due = datetime.fromisoformat(response.json['publish_after'])
        store = LocalInterviewStore(self.private, COVERAGE)
        with store.card(slug) as entries:
            item, = entries.values()
        url = f'/regional/events/{slug}/interviews/{interview_article_key(item)}'
        self.assertEqual(self.client.get(url).status_code, 404)
        output = {'decision': 'publish', 'headline': 'The work behind the exits',
                  'sections': [{'kind': 'paragraph', 'text': 'Guest Fighter added a round of footwork after practice.'},
                               {'kind': 'quote', 'text': quote},
                               {'kind': 'paragraph', 'text': 'Shorter combinations were part of that shift.'}]}
        event_lookup = Mock(return_value={'title': 'Battle at the Hive 5', 'bouts': []})
        with patch('interview_articles.request_json', return_value=output):
            process_articles(store, 'mock', 'mock', event_lookup, Mock(), clock=lambda: due - timedelta(minutes=1))
            process_articles(store, 'mock', 'mock', event_lookup, Mock(), clock=lambda: due)
        article = self.client.get(url)
        self.assertEqual(article.status_code, 200)
        self.assertIn(quote.encode(), article.data)
        self.assertNotIn(b'Private interview question', article.data)

    def test_summary_generates_without_quotes_and_publishes_only_when_due(self):
        item = submitted_interview(dict(submission_id='camp-2', guest='Guest Fighter', summary=self.summary,
                                       on_record=True), 'standalone', 'mma', 'aiden-dot')
        store = LocalInterviewStore(self.private, COVERAGE)
        with store.card('standalone', write=True) as entries:
            entries[item.storage_pair] = item
        output = {'decision': 'publish', 'headline': 'Footwork shapes the next step',
                  'sections': [{'kind': 'paragraph', 'text': 'Guest Fighter spent camp sharpening his exits.'},
                               {'kind': 'paragraph', 'text': 'He shortened his combinations to leave room to move.'}]}
        due = datetime.fromisoformat(item.publish_after)
        with patch('interview_articles.request_json', return_value=output):
            process_articles(store, 'mock', 'mock', Mock(), Mock(), clock=lambda: due - timedelta(minutes=20))
            self.assertEqual(store.publications('standalone'), [])
            process_articles(store, 'mock', 'mock', Mock(), Mock(), clock=lambda: due)
        [(_, published)] = store.publications('standalone')
        self.assertEqual(published.title, output['headline'])
        self.assertNotIn(self.summary, published.body)
        output['sections'].append({'kind': 'quote', 'text': 'Words the guest never said'})
        with patch('interview_articles.request_json', return_value=output):
            self.assertIsNone(write_feature('mock', 'mock', 'standalone', None, item))

    def test_standalone_destination_survives_submission_and_publication(self):
        headers = {'Authorization': 'Bearer ' + self.aiden}
        payload = dict(state='MA', sport='boxing', guest='Sample Coach', role='Trainer',
                       submission_id='guest-1', on_record=True, summary=self.summary)
        check = self.client.post(self.endpoint + '/test', json=payload, headers=headers)
        self.assertEqual(check.json['state'], 'ma')
        self.assertFalse(check.json['queued'])
        for invalid in ('', 'xx', None, ['ma']):
            self.assertEqual(self.client.post(self.endpoint, json=dict(payload, state=invalid),
                                              headers=headers).status_code, 422)
        response = self.client.post(self.endpoint, json=payload, headers=headers)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.json['state'], 'ma')
        self.assertEqual(self.client.post(self.endpoint, json=dict(payload, state='ca'), headers=headers).status_code, 409)
        store = LocalInterviewStore(self.private, COVERAGE)
        with store.card('standalone', write=True) as entries:
            item, = entries.values()
            item.title = 'Preparing for fight night'
            item.body = 'The coach discussed training.'
            item.publish(datetime.now().astimezone().isoformat())
        path = '/regional/interviews/' + interview_article_key(item)

        def edition(state):
            page = BeautifulSoup(self.client.get(f'/regional/states/{state}?sport=boxing').data, 'html.parser')
            return json.loads(page.select_one('#regional-state-data').string)['stories']

        story, = [row for row in edition('ma') if row['link'] == path]
        self.assertTrue(story['interview'])
        self.assertEqual((story['sport'], story['guest'], story['role']), ('boxing', 'Sample Coach', 'Trainer'))
        self.assertIsNone(story['eventPath'])
        self.assertNotIn(path, [row['link'] for row in edition('ca')])
        article = BeautifulSoup(self.client.get(path).data, 'html.parser')
        self.assertEqual(article.main['data-regional-state'], 'ma')
        self.assertEqual(article.main['data-event-slug'], 'standalone')
        self.assertIn('Massachusetts Boxing', article.select_one('.regional-breadcrumbs').get_text())
        self.assertIn('Sample Coach', article.select_one('[aria-label="Interview guest"]').get_text())
        self.assertEqual(article.select_one('.story-card-return')['href'],
                         '/regional/states/ma?sport=boxing&coverage=interviews#stories')
        self.assertNotIn(self.summary, article.get_text())

    def test_event_submission_reaches_its_own_state_and_spotlight_catalog(self):
        slug = 'nv-lfa-248'
        payload = dict(event=slug, submission_id='nevada-1', guest='Guest Fighter', on_record=True,
                       summary=self.summary)
        response = self.client.post(self.endpoint, json=payload, headers={'Authorization': 'Bearer ' + self.aiden})
        self.assertEqual(response.status_code, 201)
        due = datetime.fromisoformat(response.json['publish_after'])
        store = LocalInterviewStore(self.private, COVERAGE)
        output = dict(decision='publish', headline='The footwork behind the finish', sections=[
            dict(kind='paragraph', text='The guest added footwork drills after practice.'),
            dict(kind='paragraph', text='Shorter combinations left room for an exit.')])
        app = self.client.application
        lookup = app.extensions['local_regional_cards'].event
        with app.test_request_context(), patch('interview_articles.request_json', return_value=output) as writer:
            process_articles(store, 'mock', 'mock', lookup, Mock(), clock=lambda: due - timedelta(minutes=1))
            self.assertEqual(writer.call_args.args[3]['event_state'], 'Nevada')
            process_articles(store, 'mock', 'mock', lookup, Mock(), clock=lambda: due)
            [(_, published)] = store.publications(slug)
            path = f'/regional/events/{slug}/interviews/{interview_article_key(published)}'
            articles, _ = app.extensions['regional_spotlight'].stories()
            self.assertEqual(articles[path]['state'], 'nv')

        def stories(state):
            response = self.client.get(f'/regional/states/{state}?sport=mma')
            page = BeautifulSoup(response.data, 'html.parser')
            return json.loads(page.select_one('#regional-state-data').string)['stories']

        [story] = [row for row in stories('nv') if row['link'] == path]
        self.assertTrue(story['interview'])
        self.assertEqual(story['eventPath'], f'/regional/events/{slug}')
        self.assertTrue(story['onCard'].startswith(f'/regional/events/{slug}#interview-'))
        self.assertNotIn(path, [row['link'] for row in stories('ca')])
