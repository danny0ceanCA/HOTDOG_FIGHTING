from datetime import datetime, timedelta, timezone
import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

from amateur_coverage import COVERAGE
from app import create_app
from interview_articles import process_articles
from interview_preview import enable_production_interview_desk, interview_article_key
from interview_storage import FighterBrief, Interview, InterviewStore
from local_interview_store import LocalInterviewStore
from mountain_cards import CARDS


class StandaloneInterviewTests(unittest.TestCase):
    base = 'https://hotdogfighting.com'
    desk_path = '/interview-desk/standalone'
    guest_name = 'Avery Lee'
    role = 'Gym photographer'
    topic = 'What the ringside camera misses'

    def setUp(self):
        db = Path(self.enterContext(TemporaryDirectory())) / 'news.db'
        self.app = create_app(db, discussion_database_url='')
        self.store = InterviewStore('', COVERAGE)
        self.enterContext(patch('interview_preview.InterviewStore', return_value=self.store))
        self.enterContext(patch('interview_preview.settings', return_value=('test-voice', '')))
        with patch.dict(os.environ, dict(INTERVIEW_DATABASE_URL='test', INTERVIEW_SESSION_KEY='test-key-' * 5,
                        INTERVIEW_OWNER_KEY_HASH=hashlib.sha256(b'owner').hexdigest(), INTERVIEW_AUTO_PUBLISH='1')):
            enable_production_interview_desk(self.app)
        self.owner, self.guest, self.reader = [self.app.test_client() for _ in range(3)]
        login = '/interview-desk/login'
        token = self.page(self.owner, login).select_one('input[name=csrf]')['value']
        self.assertEqual(self.post(self.owner, login, csrf=token, passcode='owner').status_code, 302)

    def post(self, client, path, **fields):
        return client.post(path, data=fields, base_url=self.base)

    def page(self, client, path):
        response = client.get(path, base_url=self.base)
        self.assertEqual(response.status_code, 200, path)
        return BeautifulSoup(response.data, 'html.parser')

    def owner_form(self):
        form = self.page(self.owner, self.desk_path).select_one('input[name=request_id]').find_parent('form')
        hidden = {el['name']: el['value'] for el in form.select('input[type=hidden][name]')}
        return dict(hidden, name=self.guest_name, guest_role=self.role, topic=self.topic, sport='boxing')

    def create(self, fields):
        response = self.post(self.owner, self.desk_path, **fields)
        self.assertIn(response.status_code, (302, 303))
        desk = self.page(self.owner, self.desk_path)
        return {urlsplit(a['href']).path for a in desk.select('a[href*="/interview-invite/standalone/"]')}

    def test_card_demo_is_single_use_and_cannot_create_an_article(self):
        slug = 'ut-fierce-fc-55'
        desk = '/interview-desk?event=' + slug
        create = '/interview-desk/' + slug + '/demo-invite'
        csrf = self.page(self.owner, desk).select_one('form[action$="/demo-invite"] [name=csrf]')['value']
        first = self.post(self.owner, create, csrf=csrf, name='Zack Partridge')
        repeated = self.post(self.owner, create, csrf=csrf, name='zack   partridge')
        self.assertEqual((first.status_code, repeated.status_code), (303, 303))
        self.assertEqual(first.location, repeated.location)
        page = self.page(self.owner, desk)
        invite = urlsplit(page.select_one('textarea[id^="demo-link-"]').get_text(strip=True)).path
        self.assertIn('/demo/', invite)
        with self.store.card(slug, write=True) as entries:
            item, = entries.values()
            item.expires -= timedelta(days=30)
        consent = self.page(self.guest, invite)
        self.assertIn('Fierce FC 55', consent.get_text())
        self.assertIsNone(consent.select_one('[name=publication_notice]'))
        token = consent.select_one('[name=csrf]')['value']
        self.assertEqual(self.post(self.guest, invite, csrf=token, consent='yes',
                                   publication_notice='auto-v1').status_code, 302)
        self.assertEqual(self.reader.get(invite, base_url=self.base).status_code, 410)
        self.assertEqual(self.guest.get(invite, base_url=self.base).location, '/interview')
        self.assertEqual(self.post(self.guest, invite, csrf=token, consent='yes').status_code, 410)
        form = self.page(self.guest, '/interview').select_one('#voice-submission[data-demo]')
        self.assertIsNone(form.select_one('[name=transcript]'))
        token = form.select_one('[name=csrf]')['value']
        self.assertEqual(self.post(self.guest, '/interview', csrf=token).status_code, 409)
        clock = 1_800_000_000
        busy = HTTPError('https://example.test', 429, 'Busy', {}, None)
        with patch('interview_preview.create_voice_session', side_effect=[busy, ('demo-call', 'answer')]) as voice, patch(
                'interview_preview.Timer'), patch('interview_preview.time', return_value=clock):
            path = '/interview/voice-session'
            refusal = self.post(self.guest, path, csrf=token, sdp='v=0')
            self.assertEqual(refusal.status_code, 429)
            self.assertTrue(refusal.json['retryable'])
            self.assertEqual(self.post(self.guest, path, csrf=token, sdp='v=0').status_code, 200)
            duplicate = self.post(self.guest, path, csrf=token, sdp='v=0')
            self.assertEqual(duplicate.status_code, 409)
            self.assertFalse(duplicate.json.get('retryable'))
            self.assertEqual(voice.call_count, 2)
            self.assertEqual(voice.call_args.args[-1]['voice_minutes'], 2)
        with self.store.card(slug) as entries:
            item, = entries.values()
            self.assertEqual(item.voice_hangup_at, clock + 120)
        transcript = json.dumps([['Demo', 'Sample answer']])
        self.assertEqual(self.post(self.guest, '/interview/checkpoint', csrf=token,
                                   transcript=transcript, sequence='1').status_code, 409)
        self.assertEqual(self.guest.get(invite, base_url=self.base).status_code, 410)
        with patch('interview_preview.time', return_value=clock + 121), patch(
                'interview_preview.hang_up', return_value=True):
            self.app.extensions['end_overdue_voice_sessions']()
        with self.store.card(slug) as entries:
            item, = entries.values()
            self.assertEqual(item.status, 'Demo ended')
        self.assertIsNotNone(self.page(self.guest, '/interview').select_one('#voice-submission[data-demo]'))
        for _ in range(2):
            result = self.post(self.guest, '/interview', csrf=token, transcript=transcript, demo_outcome='complete')
            self.assertEqual((result.status_code, result.location), (303, '/interview/demo-complete'))
        with self.store.card(slug) as entries:
            item, = entries.values()
            self.assertEqual(item.status, 'Demo complete')
            self.assertFalse(item.transcript or item.title or item.body or item.auto_publish_consent or item.article_state)
            self.assertIsNone(item.published_at)
        self.assertEqual(self.store.publications(slug), [])
        self.assertIn('Demo complete', self.page(self.owner, desk).get_text())

    def test_owner_can_expire_an_unused_demo(self):
        slug = 'ut-fierce-fc-55'
        desk = '/interview-desk?event=' + slug
        create = '/interview-desk/' + slug + '/demo-invite'
        token = self.page(self.owner, desk).select_one('form[action$="/demo-invite"] [name=csrf]')['value']
        self.assertEqual(self.post(self.owner, create, csrf=token, name='Zack Partridge').status_code, 303)
        page = self.page(self.owner, desk)
        invite = urlsplit(page.select_one('textarea[id^="demo-link-"]').get_text(strip=True)).path
        expire = page.select_one('form[action$="/expire"]')
        consent = self.page(self.guest, invite).select_one('[name=csrf]')['value']
        self.assertEqual(self.post(self.guest, expire['action'], csrf=consent).status_code, 403)
        self.assertEqual(self.post(self.owner, expire['action'], csrf=token).status_code, 303)
        self.assertEqual(self.guest.get(invite, base_url=self.base).status_code, 410)
        self.assertEqual(self.post(self.guest, invite, csrf=consent, consent='yes').status_code, 410)

    def test_demo_open_timestamps_distinguish_guest_views_from_previews_and_consent(self):
        slug = 'ut-fierce-fc-55'
        desk = '/interview-desk?event=' + slug
        owner_csrf = self.page(self.owner, desk).select_one('form[action$="/demo-invite"] [name=csrf]')['value']
        self.post(self.owner, f'/interview-desk/{slug}/demo-invite', csrf=owner_csrf, name='Zack Partridge')
        row = self.page(self.owner, desk).select_one('section[id^="demo-"]')
        self.assertIn('No opens recorded.', row.get_text())
        invite = urlsplit(row.select_one('textarea').get_text(strip=True)).path
        guest_form = self.page(self.guest, invite).select_one('form[data-demo-open-url]')
        guest_csrf = guest_form.select_one('[name=csrf]')['value']
        opened = guest_form['data-demo-open-url']
        self.assertEqual(self.app.test_client().get(opened, base_url=self.base).status_code, 405)
        self.assertEqual(self.post(self.guest, opened, csrf='wrong').status_code, 400)
        self.assertEqual(self.post(self.owner, opened, csrf=owner_csrf).status_code, 204)
        self.assertFalse(self.page(self.owner, desk).select('section[id^="demo-"] time'))
        first = datetime(2026, 12, 9, 18, 10, tzinfo=timezone.utc)
        later = first + timedelta(minutes=12)
        with patch('interview_preview.datetime', wraps=datetime) as clock:
            clock.now.side_effect = [first, later]
            for _ in range(2):
                self.assertEqual(self.post(self.guest, opened, csrf=guest_csrf).status_code, 204)
        row = self.page(self.owner, desk).select_one('section[id^="demo-"]')
        self.assertIn('Opened · awaiting acceptance', row.get_text())
        self.assertEqual([time['datetime'] for time in row.select('time')],
                         [item.isoformat(timespec='microseconds') for item in (first, later)])
        with self.store.card(slug) as entries:
            item, = entries.values()
            self.assertEqual(item.status, 'Invited')
            self.assertFalse(item.consented_at or item.voice_session_id)

    def test_reusable_demo_loads_both_corners_and_carries_conversation_only_on_its_own_link(self):
        slug = 'ut-fierce-fc-55'
        desk = '/interview-desk?event=' + slug
        create = '/interview-desk/' + slug + '/demo-invite'
        owner_token = self.page(self.owner, desk).select_one('form[action$="/demo-invite"] [name=csrf]')['value']
        briefs = {fighter: FighterBrief(opponent, f'Research for {fighter}')
                  for red, blue, _, _ in CARDS[slug]['bouts']
                  for fighter, opponent in ((red, blue), (blue, red))}
        self.assertEqual(self.store.submit_briefs(slug, briefs), 24)

        def create_demo(name):
            result = self.post(self.owner, create, csrf=owner_token, name=name, reusable='yes')
            card = self.page(self.owner, desk).find(id=urlsplit(result.location).fragment)
            return urlsplit(card.select_one('textarea').get_text(strip=True)).path

        def accept(client, link):
            token = self.page(client, link).select_one('[name=csrf]')['value']
            self.assertEqual(self.post(client, link, csrf=token, consent='yes').location, '/interview')
            form = self.page(client, '/interview').select_one('#voice-submission[data-checkpoint-url]')
            return form.select_one('[name=csrf]')['value']

        invite = create_demo('Zack Partridge')
        other = create_demo('Other Guest')
        token = accept(self.guest, invite)
        with patch('interview_preview.create_voice_session', side_effect=[
            ('demo-first', 'answer'), ('demo-returning', 'answer'), ('demo-other', 'answer'),
        ]) as voice, patch('interview_preview.Timer'), patch('interview_preview.hang_up', return_value=True):
            path = '/interview/voice-session'
            self.assertEqual(self.post(self.guest, path, csrf=token, sdp='v=0').status_code, 200)
            first = voice.call_args.args[-1]
            for fighter in briefs:
                self.assertIn(f'Research for {fighter}', first['demo_card_research'])
            self.assertEqual(first['demo_memory'], '')
            transcript = json.dumps([['Demo', 'Watch the late takedown defense.']])
            self.assertEqual(self.post(self.guest, '/interview/checkpoint', csrf=token,
                                       transcript=transcript, sequence='1').status_code, 204)
            self.assertEqual(self.post(self.guest, '/interview', csrf=token,
                                       demo_outcome='complete').status_code, 303)
            self.app.extensions['end_overdue_voice_sessions']()
            again = accept(self.guest, invite)
            self.assertEqual(self.post(self.guest, '/interview/checkpoint', csrf=token,
                                       transcript=transcript, sequence='2').status_code, 410)
            self.assertEqual(self.post(self.guest, path, csrf=again, sdp='v=0').status_code, 200)
            self.assertIn('Watch the late takedown defense.', voice.call_args.args[-1]['demo_memory'])
            self.assertEqual(self.post(self.reader, path, csrf=accept(self.reader, other), sdp='v=0').status_code, 200)
            self.assertEqual(voice.call_args.args[-1]['demo_memory'], '')
        self.assertEqual(self.store.publications(slug), [])

    def test_demo_closes_immediately_after_finish_or_an_incomplete_provider_response(self):
        slug = 'ut-fierce-fc-55'
        desk = '/interview-desk?event=' + slug
        for name, answer, expected in (('Guest one', 'answer', 'Demo complete'),
                                       ('Guest two', None, 'Demo interrupted')):
            with self.subTest(name=name), patch('interview_preview.create_voice_session', return_value=(name, answer)), patch(
                    'interview_preview.Timer') as timers, patch('interview_preview.hang_up', return_value=True) as hangup:
                token = self.page(self.owner, desk).select_one('form[action$="/demo-invite"] [name=csrf]')['value']
                response = self.post(self.owner, '/interview-desk/' + slug + '/demo-invite', csrf=token, name=name)
                section = self.page(self.owner, desk).find(id=urlsplit(response.location).fragment)
                invite = urlsplit(section.select_one('textarea').get_text(strip=True)).path
                consent = self.page(self.guest, invite).select_one('[name=csrf]')['value']
                self.assertEqual(self.post(self.guest, invite, csrf=consent, consent='yes').status_code, 302)
                form = self.page(self.guest, '/interview').select_one('#voice-submission')
                token = form.select_one('[name=csrf]')['value']
                voice = self.post(self.guest, '/interview/voice-session', csrf=token, sdp='v=0')
                self.assertEqual(voice.status_code, 200 if answer else 502)
                if answer:
                    self.assertEqual(self.post(self.guest, '/interview', csrf=token, demo_outcome='complete').status_code, 303)
                delay, callback = timers.call_args.args
                self.assertEqual(delay, 0)
                callback(*timers.call_args.kwargs['args'])
                hangup.assert_called_once_with('test-voice', name)
                with self.store.card(slug) as entries:
                    item = next(row for row in entries.values() if row.participant_name == name)
                    self.assertEqual(item.status, expected)
                    self.assertIsNone(item.voice_hangup_at)

    def test_uncertain_demo_setup_is_interrupted_and_requires_a_new_link(self):
        slug = 'ut-fierce-fc-55'
        desk = '/interview-desk?event=' + slug
        create = f'/interview-desk/{slug}/demo-invite'
        token = self.page(self.owner, desk).select_one('form[action$="/demo-invite"] [name=csrf]')['value']
        first = self.post(self.owner, create, csrf=token, name='Zack Partridge')
        invite = urlsplit(self.page(self.owner, desk).select_one('textarea[id^="demo-link-"]').get_text()).path
        consent = self.page(self.guest, invite).select_one('[name=csrf]')['value']
        self.assertEqual(self.post(self.guest, invite, csrf=consent, consent='yes').status_code, 302)
        path = '/interview/voice-session'
        with patch('interview_preview.create_voice_session', side_effect=TimeoutError) as voice:
            self.assertEqual(self.post(self.guest, path, csrf=consent, sdp='v=0').status_code, 502)
            self.assertEqual(self.post(self.guest, path, csrf=consent, sdp='v=0').status_code, 410)
            voice.assert_called_once()
        self.assertIn('Demo interrupted', self.page(self.owner, desk).get_text())
        replacement = self.post(self.owner, create, csrf=token, name='Zack Partridge')
        self.assertNotEqual(first.location, replacement.location)

    def test_only_owner_creates_links_and_repeat_guests_have_independent_interviews(self):
        fields = self.owner_form()
        self.assertIn(self.reader.get(self.desk_path, base_url=self.base).status_code, (302, 403))
        self.assertIn(self.post(self.reader, self.desk_path, **fields).status_code, (400, 403))
        original, = self.create(fields)
        self.assertEqual(self.create(fields), {original})
        another = dict(self.owner_form(), topic='Mentoring new photographers')
        links = self.create(another)
        self.assertEqual(len(links), 2)
        second, = links - {original}
        for path, expected in [(original, self.topic), (second, another['topic'])]:
            page = self.page(self.guest, path)
            self.assertNotIn(expected, str(page))
            self.assertIn(self.guest_name, page.get_text())
            self.assertNotIn('vs.', page.get_text())
        with self.store.card('standalone') as entries:
            self.assertEqual(len({interview_article_key(row) for row in entries.values()}), 2)

    def test_long_invite_checkpoints_and_submits_complete_multibyte_transcript(self):
        invite, = self.create(dict(self.owner_form(), minutes='120'))
        consent = self.page(self.guest, invite)
        csrf = consent.select_one('[name=csrf]')['value']
        self.assertEqual(self.post(self.guest, invite, csrf=csrf, consent='yes').status_code, 302)
        form = self.page(self.guest, '/interview').select_one('#voice-submission')
        csrf = form.select_one('[name=csrf]')['value']
        with patch('interview_preview.create_voice_session', return_value=('long-call', 'answer')), patch('interview_preview.Timer'):
            self.assertEqual(self.post(self.guest, '/interview/voice-session', csrf=csrf, sdp='v=0').status_code, 200)
        text = ('🎙' * 160_000) + ' Here is my last answer.'
        turns = [['Guest', text]]
        data = dict(csrf=csrf, sequence='42', transcript=json.dumps(turns))
        self.assertEqual(self.post(self.guest, form['data-checkpoint-url'], **data).status_code, 204)
        self.assertEqual(self.post(self.guest, form['data-checkpoint-url'], **dict(
            data, transcript=json.dumps([['Guest', 'x' * 300_000]]), sequence='43')).status_code, 400)
        self.assertEqual(self.post(self.guest, '/interview', **data).status_code, 302)
        with self.store.card('standalone') as entries:
            guest, = entries.values()
            self.assertEqual(guest.transcript, turns)
            self.assertEqual(guest.status, 'Draft ready')

    def test_durable_storage_keeps_guest_identity_and_private_research_separate_from_published_fields(self):
        path = Path(self.enterContext(TemporaryDirectory())) / 'desk.sqlite3'
        store = LocalInterviewStore(path, {})
        guest = Interview(self.guest_name, '', interview_kind='standalone', guest_id='guest-1',
                          status='Published', title='Ringside', body='Published story.', sport='boxing', coverage_state='tx',
                          topic=self.topic, guest_role=self.role, transcript=[['Guest', 'Private answer.']],
                          published_at='2026-12-06T12:00:00+00:00')
        with store.card('standalone', write=True) as entries:
            entries[guest.storage_pair] = guest
        restarted = LocalInterviewStore(path, {})
        with restarted.card('standalone') as entries:
            self.assertEqual(entries[guest.storage_pair], guest)
        (slug, story), = restarted.publications()
        self.assertEqual(slug, 'standalone')
        self.assertEqual((story.participant_name, story.guest_role, story.sport),
                         (self.guest_name, self.role, 'boxing'))
        self.assertEqual(story.coverage_state, 'tx')
        self.assertEqual(interview_article_key(story), interview_article_key(guest))
        self.assertFalse(hasattr(story, 'transcript'))
        self.assertFalse(hasattr(story, 'topic'))

    def test_preexisting_guest_interviews_stay_in_california(self):
        store = LocalInterviewStore(Path(self.enterContext(TemporaryDirectory())) / 'desk.sqlite3', {})
        guest = Interview(self.guest_name, '', interview_kind='standalone', guest_id='old-guest',
                          status='Published', title='Ringside', body='Published story.', sport='boxing')
        details = guest.storage_details()
        del details['coverage_state']
        with store.transaction(write=True) as conn:
            conn.execute('INSERT INTO interviews VALUES (?, ?, ?, ?, ?)',
                         ('standalone', *guest.storage_pair, guest.expires.isoformat(), json.dumps(details)))
        with store.card('standalone') as entries:
            self.assertEqual(entries[guest.storage_pair].coverage_state, 'ca')
        self.assertEqual(store.publications('standalone')[0][1].coverage_state, 'ca')
        self.assertNotIn('coverage_state', Interview('A', 'B').storage_details())

    def test_guest_state_selector_validates_and_preserves_the_destination_on_replacement(self):
        desk = self.page(self.owner, self.desk_path)
        options = desk.select('#guest-state[required] option[value]:not([value=""])')
        self.assertEqual([option.text for option in options],
                         sorted(self.app.jinja_env.globals['regional_state_names'].values()))
        fields = self.owner_form()
        for state in ('', 'zz'):
            self.assertEqual(self.post(self.owner, self.desk_path, **fields, state=state).status_code, 422)
        invalid = self.post(self.owner, self.desk_path, **dict(fields, topic='', state='tx'))
        self.assertIsNotNone(BeautifulSoup(invalid.data, 'html.parser').select_one('#guest-state [value=tx][selected]'))
        original, = self.create(dict(fields, state='tx'))
        self.assertEqual(self.post(self.owner, self.desk_path, **fields, state='ca').status_code, 409)
        desk = self.page(self.owner, self.desk_path)
        self.assertIn('Texas Boxing', desk.select_one('article .desk-ed-kicker').text)
        form = desk.select_one('article form[action$="/manage-invite"]')
        params = {el['name']: el['value'] for el in form.select('input[type=hidden]')}
        self.assertEqual(self.post(self.owner, form['action'], **params, action='replace').status_code, 303)
        replacement = self.page(self.owner, self.desk_path).select_one('article [data-share-path] a')['href']
        self.assertNotEqual(urlsplit(replacement).path, original)
        with self.store.card('standalone', write=True) as entries:
            item, = entries.values()
            self.assertEqual(item.coverage_state, 'tx')
            item.publish(datetime.now(timezone.utc).isoformat())
        self.assertEqual(self.store.publications('standalone')[0][1].coverage_state, 'tx')

    def test_duration_field_rejects_invalid_values_and_accepts_both_limits(self):
        control = self.page(self.owner, self.desk_path).select_one('input[name=minutes]')
        self.assertEqual((control['min'], control['max'], control['value']), ('1', '120', '5'))
        fields = self.owner_form()
        for value in ('', '0', '121', '-1', '1.5', 'ten'):
            with self.subTest(value=value):
                self.assertEqual(self.post(self.owner, self.desk_path, **fields, minutes=value).status_code, 422)
        one, = self.create(dict(fields, minutes='1'))
        self.assertIn('up to 1 minute.', self.page(self.guest, one).get_text())
        self.assertEqual(self.post(self.owner, self.desk_path, **fields, minutes='120').status_code, 409)
        long_link, = self.create(dict(self.owner_form(), minutes='120')) - {one}
        self.assertIn('up to 120 minutes.', self.page(self.guest, long_link).get_text())

    def test_guest_call_recovers_and_publishes_verified_quotes_in_the_selected_sport(self):
        invite, = self.create(dict(self.owner_form(), minutes='37'))
        consent = self.page(self.guest, invite)
        self.assertIn('may publish automatically', consent.get_text())
        fields = {el['name']: el['value'] for el in consent.select('input[type=hidden][name]')}
        self.assertEqual(self.post(self.guest, invite, **fields, consent='yes').location, '/interview')
        call = self.page(self.guest, '/interview')
        self.assertNotIn(self.topic, str(call))
        self.assertIsNotNone(call.select_one('[data-speaker="Guest"]'))
        voice_form = call.select_one('#voice-submission')
        csrf = voice_form.select_one('[name=csrf]')['value']
        with patch('interview_preview.create_voice_session', return_value=('standalone-call', 'answer')) as start, \
                patch('interview_preview.Timer') as timer:
            connected = self.post(self.guest, '/interview/voice-session', csrf=csrf, sdp='v=0', minutes='120')
            self.assertEqual(connected.status_code, 200)
            self.assertAlmostEqual(connected.json['seconds_remaining'], 37 * 60, delta=2)
            self.assertAlmostEqual(timer.call_args.args[0], 37 * 60, delta=2)
            self.assertEqual(self.post(self.guest, '/interview/voice-session', csrf=csrf, sdp='v=0').status_code, 409)
            start.assert_called_once()
            self.assertEqual(start.call_args.args[-1]['voice_minutes'], 37)
            self.assertEqual(start.call_args.args[-1]['topic'], self.topic)

        quote = 'I watch the corner as much as the round.'
        private_question = 'What is the first thing you frame from your seat?'
        answer = quote + ' My best pictures are the quiet seconds when a coach puts down the towel and waits for a fighter to say something.'
        submitted = dict(csrf=csrf, sequence='4', transcript=json.dumps([['Interviewer', private_question], ['Guest', answer]]))
        self.assertEqual(self.post(self.guest, voice_form['data-checkpoint-url'], **submitted).status_code, 204)
        self.assertEqual(self.reader.get(invite, base_url=self.base).status_code, 410)
        self.assertEqual(self.guest.get(invite, base_url=self.base).location, '/interview')
        recovered = self.page(self.guest, '/interview')
        self.assertNotIn(self.topic, str(recovered))
        self.assertIn(answer, recovered.select_one('#voice-checkpoint').string)
        self.assertEqual(self.post(self.guest, '/interview', **submitted).location, '/interview/thanks')

        with self.store.card('standalone') as entries:
            item, = entries.values()
            self.assertEqual(item.opponent, '')
            self.assertEqual(item.transcript, json.loads(submitted['transcript']))
            due = datetime.fromisoformat(item.publish_after)
            self.assertEqual(due - datetime.fromisoformat(item.drafted_at), timedelta(minutes=10))
            path = '/regional/interviews/' + interview_article_key(item)
        feature = dict(decision='publish', headline='A ringside photographer watches the corner', sections=[
            dict(kind='paragraph', text='Avery Lee described working ringside as a photographer.'),
            dict(kind='quote', text=quote),
            dict(kind='paragraph', text='Lee waits for the quiet seconds between rounds.')])

        def tick(when):
            def no_card_lookup(slug):
                self.fail(f'Standalone publication looked up event {slug}')
            process_articles(self.store, 'test-key', 'test-model', no_card_lookup,
                             self.app.logger, clock=lambda: when)

        with patch('interview_articles.request_json', return_value=feature) as writer:
            tick(due - timedelta(minutes=9))
            tick(due - timedelta(seconds=1))
            self.assertEqual(self.reader.get(path, base_url=self.base).status_code, 404)
            tick(due)
            writer.assert_called_once()
            writer_data = writer.call_args.args[3]
            self.assertIn(self.topic, writer_data.values())
            self.assertNotIn('opponent', writer_data)
        story = self.page(self.reader, path)
        self.assertIn(quote, story.get_text())
        self.assertNotIn(private_question, story.get_text())
        self.assertNotIn(invite, str(story))
        self.assertIsNotNone(story.find(attrs={'data-share-path': path}))
        feed = self.page(self.reader, '/regional/boxing')
        link = feed.select_one(f'#amateur-boxing .coverage-feed a[href="{path}"]')
        self.assertIsNotNone(link)
        self.assertEqual(link.get_text(strip=True), feature['headline'])
        self.assertIsNone(feed.select_one(f'#amateur-mma a[href="{path}"]'))
        self.assertIsNone(link.find_parent('article').select_one('a[href*="/regional/events/"]'))

        review = self.page(self.owner, self.desk_path).select_one('a[href$="/review"]')['href']
        self.assertEqual(self.reader.get(review, base_url=self.base).status_code, 403)
        editor = self.page(self.owner, review)
        self.assertIn(private_question, editor.get_text())
        withdrawn = self.post(self.owner, review, csrf=editor.select_one('[name=csrf]')['value'],
                              revision=editor.select_one('[name=revision]')['value'],
                              title=feature['headline'], body=editor.select_one('#body').text, action='withdraw')
        self.assertIn(withdrawn.status_code, (302, 303))
        self.assertEqual(self.reader.get(path, base_url=self.base).status_code, 404)
        self.assertNotIn(feature['headline'], self.page(self.reader, '/regional/boxing').get_text())
