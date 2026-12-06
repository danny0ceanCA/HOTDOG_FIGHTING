from contextlib import closing
from datetime import datetime, timedelta, timezone
import hashlib
from io import BytesIO
import json
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

from amateur_coverage import COVERAGE
from amateur_events import brief_submission_cards
from app import create_app
from interview_articles import process_articles, queue_article
from interview_preview import enable_production_interview_desk, interview_article_key
from interview_storage import Interview, InterviewStore


class LiveRegionalInviteTests(unittest.TestCase):
    base = 'https://hotdogfighting.com'
    mma = 'mma-559-fights-129-l1828'
    boxing = 'boxing-700001'
    bouts = [('First Fighter', 'Second Fighter'), ('Third Fighter', 'Fourth Fighter')]

    def setUp(self):
        self.db = Path(self.enterContext(TemporaryDirectory())) / 'news.db'
        app = create_app(self.db, discussion_database_url='')
        self.store = InterviewStore('', COVERAGE)
        self.enterContext(patch('interview_preview.InterviewStore', return_value=self.store))
        self.enterContext(patch('interview_preview.settings', return_value=('test-voice', '')))
        with patch.dict(os.environ, dict(INTERVIEW_DATABASE_URL='test', INTERVIEW_SESSION_KEY='test-key-' * 5,
                INTERVIEW_OWNER_KEY_HASH=hashlib.sha256(b'owner').hexdigest(), INTERVIEW_AUTO_PUBLISH='1',
                DOT_BRIEF_UPLOAD_KEY_HASH=hashlib.sha256(b'dot').hexdigest())):
            enable_production_interview_desk(app)
        self.owner, self.dot, self.fighter = [app.test_client() for _ in range(3)]
        self.app = app
        with closing(sqlite3.connect(self.db)) as conn, conn:
            for slug, sport in [(self.mma, 'mma'), (self.boxing, 'boxing')]:
                card = dict(name='Test ' + sport, date='2026-12-12', venue='Sacramento, CA',
                            url='https://example.org/card', source='Official card')
                conn.execute('INSERT INTO amateur_event_pages VALUES (?,?,?)', (slug, sport, json.dumps(card)))
        for slug in (self.mma, self.boxing):
            self.set_lineup(slug, self.bouts)
        self.post(self.owner, '/interview-desk/login', passcode='owner')
        self.post(self.dot, '/fighter-briefs', action='sign-in', upload_key='dot')

    def set_lineup(self, slug, pairs):
        bouts = [dict(number=n, red=red, blue=blue, details='135 lbs')
                 for n, (red, blue) in enumerate(pairs, 1)]
        with closing(sqlite3.connect(self.db)) as conn, conn:
            conn.execute('INSERT OR REPLACE INTO amateur_bout_lineups VALUES (?,?)', (slug, json.dumps(bouts)))

    def page(self, client, url):
        result = client.get(url, base_url=self.base)
        self.assertEqual(result.status_code, 200, url)
        return BeautifulSoup(result.data, 'html.parser')

    def post(self, client, url, form=None, **fields):
        if form is None:
            form = self.page(client, url)
        csrf = form.select_one('[name=csrf]')['value']
        return client.post(url, base_url=self.base, data=dict(csrf=csrf, **fields))

    def desk(self, slug):
        return self.page(self.owner, '/interview-desk?event=' + slug)

    def invite(self, slug, desk):
        fighter = desk.select_one('input[aria-label="Select First Fighter"]')
        number = fighter['value']
        guard = 'pair-' + number
        fields = {'fighters': number, guard: desk.find('input', attrs={'name': guard})['value']}
        return self.post(self.owner, f'/interview-desk/{slug}/invites', desk, **fields)

    def test_imported_research_is_visible_to_owner_and_personalizes_only_the_matching_invite(self):
        for slug in (self.mma, self.boxing):
            with self.subTest(slug=slug):
                briefs = [dict(fighter=f, opponent=o, background=f'Private {slug} notes for {f}.',
                               verified_on='2026-01-01', questions=['What changed in camp?'],
                               sources=['https://example.org/research'])
                          for f, o in (self.bouts[0], self.bouts[0][::-1])]
                saved = self.post(self.dot, '/fighter-briefs', action='submit', event=slug,
                                  briefs=json.dumps(dict(event=slug, briefs=briefs)))
                self.assertIn(b'2 briefs saved', saved.data)
                desk = self.desk(slug)
                self.assertIn(self.mma, [row['value'] for row in desk.select('#event option')])
                self.assertIn(self.boxing, [row['value'] for row in desk.select('#event option')])
                for brief in briefs:
                    self.assertIn(brief['background'], desk.get_text())
                self.assertIn('What changed in camp?', desk.get_text())
                self.assertIn('https://example.org/research', str(desk))
                self.assertNotIn('Private '+slug, self.page(self.fighter, '/regional/events/'+slug).get_text())
                self.assertEqual(self.dot.get('/interview-desk?event='+slug, base_url=self.base).status_code, 302)
                self.assertIn(self.invite(slug, desk).status_code, (302, 303))
                invite = self.desk(slug).find('a', string='Open fighter view')['href']
                self.assertEqual(urlsplit(invite).netloc, 'hotdogfighting.com')
                path = urlsplit(invite).path
                self.set_lineup(slug, self.bouts[::-1])
                form = self.page(self.fighter, path)
                self.assertNotRegex(form.get_text(), r'(?i)openai|gpt-live')
                self.assertIn('voice service provider', form.get_text())
                self.assertNotIn(briefs[0]['background'], form.get_text())
                self.assertEqual(self.post(self.fighter, path, form, consent='yes').location, '/interview')
                interview = self.page(self.fighter, '/interview')
                self.assertNotRegex(interview.get_text(), r'(?i)openai|gpt-live')
                self.assertNotIn(briefs[0]['background'], interview.get_text())
                answer = BytesIO(b'{"session":{"id":"test-call"},"transport":{"sdp":"answer"}}')
                with patch('interview_voice.urlopen', return_value=answer) as provider, patch('interview_preview.Timer'):
                    voice = self.post(self.fighter, '/interview/voice-session', interview, sdp='v=0')
                self.assertEqual(voice.status_code, 200)
                prompt = json.loads(provider.call_args.args[0].data)['session']['input']
                self.assertIn(briefs[0]['background'], str(prompt))
                self.assertNotIn(briefs[1]['background'], str(prompt))
                self.assertEqual(self.fighter.get(path, base_url=self.base).status_code, 410)
                done = self.post(self.fighter, '/interview', interview,
                                 transcript=json.dumps([['Fighter', 'Camp went well.']]))
                self.assertEqual(done.status_code, 302)
                review = self.desk(slug).find('a', string='Review draft')['href']
                self.assertIn('Camp went well.', self.page(self.owner, review).get_text())
                self.assertEqual(self.dot.get(review, base_url=self.base).status_code, 403)

    def test_coach_link_uses_the_selected_fighter_brief_and_saves_the_coachs_own_words(self):
        slug = self.mma
        fighter, opponent = self.bouts[0]
        name = 'Casey Rivera'
        briefs = [dict(fighter=f, opponent=o, background=note, verified_on='2026-01-01',
                       questions=['What changed at practice?'], sources=['https://example.org/card'])
                  for f, o, note in [(fighter, opponent, 'Switches stances in camp.'),
                                     (opponent, fighter, 'Prefers morning sessions.')]]
        imported = self.post(self.dot, '/fighter-briefs', action='submit', event=slug,
                             briefs=json.dumps(dict(event=slug, briefs=briefs)))
        self.assertIn(b'2 briefs saved', imported.data)
        desk = self.desk(slug)
        self.invite(slug, desk)
        row = desk.select_one('[data-fighter-row][data-name="First Fighter"]')
        form = row.select_one('.dr-coach-form form')
        fields = {el['name']: el['value'] for el in form.select('input[type=hidden]')}
        fields['name'] = name
        self.assertEqual(self.owner.post(form['action'], data=dict(fields, pair='outdated'),
                                         base_url=self.base).status_code, 409)
        for _ in range(2):
            self.assertIn(self.owner.post(form['action'], data=fields, base_url=self.base).status_code, (302, 303))
        desk = self.desk(slug)
        links = {a['href'] for a in desk.select('a[href*="/interview-invite/"]')}
        self.assertEqual(len(links), 2)
        coach_path = urlsplit(next(link for link in links if '/coach/' in link)).path
        self.set_lineup(slug, [('First Fighter', 'Late Replacement'), self.bouts[1]])
        self.assertIn(self.fighter.get(coach_path, base_url=self.base).status_code, (404, 410))
        self.set_lineup(slug, self.bouts[::-1])
        consent = self.page(self.fighter, coach_path)
        self.assertIn(name, consent.get_text())
        self.assertIn(fighter, consent.get_text())
        self.assertNotIn(briefs[0]['background'], consent.get_text())
        self.post(self.fighter, coach_path, consent, consent='yes', publication_notice='auto-v1')
        voice = self.page(self.fighter, '/interview')
        self.assertIsNotNone(voice.select_one('[data-speaker="Coach"]'))
        answer = BytesIO(b'{"session":{"id":"coach-call"},"transport":{"sdp":"answer"}}')
        with patch('interview_voice.urlopen', return_value=answer) as provider, patch('interview_preview.Timer'):
            self.assertEqual(self.post(self.fighter, '/interview/voice-session', voice, sdp='v=0').status_code, 200)
        instructions = str(json.loads(provider.call_args.args[0].data)['session']['input'])
        self.assertIn(name, instructions)
        self.assertIn(briefs[0]['background'], instructions)
        self.assertNotIn(briefs[1]['background'], instructions)
        transcript = [['Coach', 'We practice it every Thursday.']]
        submitted = self.post(self.fighter, '/interview', voice, transcript=json.dumps(transcript))
        self.assertEqual(submitted.location, '/interview/thanks')
        with self.store.card(slug) as entries:
            [coach] = [item for item in entries.values() if item.interview_kind == 'coach']
            self.assertEqual((coach.coach_name, coach.fighter, coach.opponent), (name, fighter, opponent))
            self.assertEqual(coach.transcript, transcript)
            self.assertIsNotNone(coach.publish_after)
            self.assertEqual(entries[fighter, opponent].status, 'Invited')
            self.assertNotEqual(interview_article_key(coach), interview_article_key(entries[fighter, opponent]))

    def test_consented_interview_writes_a_feature_and_publishes_only_when_due(self):
        slug, pair = self.mma, self.bouts[0]
        self.invite(slug, self.desk(slug))
        path = urlsplit(self.desk(slug).find('a', string='Open fighter view')['href']).path
        consent = self.page(self.fighter, path)
        self.assertIn('may publish automatically', consent.get_text())
        notice = consent.select_one('[name=publication_notice]')['value']
        self.post(self.fighter, path, consent, consent='yes', publication_notice=notice)
        voice = self.page(self.fighter, '/interview')
        self.assertEqual(voice.select_one('#voice-submission')['data-thanks'], '/interview/thanks')
        with self.store.card(slug, write=True) as entries:
            entries[pair].voice_session_id = 'fixture-call'
        quote = 'My coach put me on the fence at the end of the round.'
        transcript = [['Interviewer', 'Private interview question.'], ['Fighter', quote + ' I had to get out before the bell and then repeat it with a fresh partner. We did that all week.']]
        self.assertEqual(self.post(self.fighter, '/interview', voice, transcript=json.dumps(transcript)).status_code, 302)
        with self.store.card(slug) as entries:
            item = entries[pair]
            due = datetime.fromisoformat(item.publish_after)
            self.assertEqual(due - datetime.fromisoformat(item.drafted_at), timedelta(minutes=10))
        public_path = f'/regional/events/{slug}/interviews/{interview_article_key(item)}'
        self.assertEqual(self.fighter.get(public_path, base_url=self.base).status_code, 404)
        payload = dict(decision='publish', headline='Getting off the fence', sections=[
            dict(kind='paragraph', text='First Fighter described a rough round.'),
            dict(kind='heading', text='The drill'),
            dict(kind='quote', text=quote),
            dict(kind='paragraph', text='The team repeated the drill all week.')])
        def run(when):
            process_articles(self.store, 'test', 'test-model', lambda slug: brief_submission_cards(self.db).get(slug),
                             self.app.logger, clock=lambda: when)
        with patch('interview_articles.request_json', return_value=payload) as writer:
            run(due - timedelta(minutes=9))
            self.assertEqual(self.fighter.get(public_path, base_url=self.base).status_code, 404)
            run(due - timedelta(seconds=1))
            self.assertEqual(self.fighter.get(public_path, base_url=self.base).status_code, 404)
            run(due)
            run(due + timedelta(seconds=15))
            writer.assert_called_once()
        published = self.page(self.fighter, public_path)
        self.assertEqual(published.select_one('.story-prose h2').get_text(strip=True), 'The drill')
        self.assertIn(quote, published.get_text())
        self.assertNotIn('Private interview question.', published.get_text())
        edit = self.desk(slug).find('a', string='Edit article')['href']
        form = self.page(self.owner, edit)
        self.assertEqual(self.post(self.owner, edit, form, action='withdraw', title=payload['headline'],
                                   body=form.select_one('#body').text,
                                   revision=form.select_one('[name=revision]')['value']).status_code, 302)
        run(due + timedelta(minutes=1))
        self.assertEqual(self.fighter.get(public_path, base_url=self.base).status_code, 404)

    def test_replaced_matchup_cannot_create_an_invite_from_old_owner_form(self):
        old = self.desk(self.mma)
        self.set_lineup(self.mma, [('First Fighter', 'New Opponent')])
        self.invite(self.mma, old)
        with self.store.card(self.mma) as entries:
            self.assertFalse(entries)
        self.assertIn(self.invite(self.mma, self.desk(self.mma)).status_code, (302, 303))
        with self.store.card(self.mma) as entries:
            self.assertEqual(set(entries), {('First Fighter', 'New Opponent')})

    def test_editor_can_find_correct_and_withdraw_a_story_after_a_bout_is_replaced(self):
        slug = self.mma
        original = self.bouts[0]
        replacement = (original[0], 'Replacement Fighter')
        story = Interview(*original, status='Published', title='The original camp',
                          transcript=[['Fighter', 'We trained after work.']], body='The published feature.',
                          published_at='2026-12-04T20:00:00+00:00', article_state='published')
        with self.store.card(slug, write=True) as entries:
            entries[original] = story
        old_edit = self.desk(slug).find('a', string='Edit article')['href']
        public = f'/regional/events/{slug}/interviews/{interview_article_key(story)}'
        self.set_lineup(slug, [replacement])
        with self.store.card(slug, write=True) as entries:
            entries[replacement] = Interview(*replacement, status='Draft ready', title='The new matchup')

        self.assertEqual(self.fighter.get(public, base_url=self.base).status_code, 200)
        self.assertEqual(self.dot.get(old_edit, base_url=self.base).status_code, 403)
        editor = self.page(self.owner, old_edit)
        self.assertIn('We trained after work.', editor.get_text())
        self.assertIn('This matchup has left the current lineup.', editor.get_text())
        previous = self.desk(slug).select_one('#previous-matchups')
        self.assertIsNotNone(previous.find('a', href=old_edit))
        self.assertIn(original[1], previous.get_text())
        self.assertNotIn(replacement[1], previous.get_text())
        self.assertEqual(self.post(self.owner, old_edit, editor, action='withdraw', title=story.title,
                                   body=story.body, revision=editor.select_one('[name=revision]')['value']).status_code, 302)
        self.assertEqual(self.fighter.get(public, base_url=self.base).status_code, 404)
        self.set_lineup(slug, [])
        self.assertIsNotNone(self.desk(slug).select_one('#previous-matchups').find('a', href=old_edit))
        editor = self.page(self.owner, old_edit)
        live = self.post(self.owner, old_edit, editor, action='publish', title='A look back at camp',
                         body='They trained after work.', revision=editor.select_one('[name=revision]')['value'])
        self.assertEqual(live.location, public)
        self.assertEqual(self.page(self.fighter, public).h1.get_text(strip=True), 'A look back at camp')
        with self.store.card(slug) as entries:
            self.assertEqual(entries[replacement].status, 'Draft ready')
            self.assertEqual(entries[replacement].title, 'The new matchup')

    def test_promoter_reservation_is_owner_only_and_separate_from_fighter_capacity(self):
        bouts = self.bouts + [('Fifth Fighter', 'Sixth Fighter')]
        self.set_lineup(self.mma, bouts)
        desk = self.desk(self.mma)
        form = desk.select_one('#promoter-interview form')
        action = form['action']
        other = self.page(self.dot, '/fighter-briefs')
        self.assertEqual(self.post(self.dot, action, other, name='Morgan').status_code, 403)
        for minutes in ('4', '8', '11', '5.5'):
            self.assertEqual(self.post(self.owner, action, form, name='Morgan', minutes=minutes).status_code, 400)
        self.assertEqual(self.post(self.owner, action, form, name='Morgan Lee').status_code, 302)
        link = self.desk(self.mma).find('a', string='Open promoter view')['href']
        self.assertIn('6 minutes', self.page(self.fighter, urlsplit(link).path).get_text())
        self.post(self.owner, action, form, name='Someone Else', minutes='5')
        self.post(self.owner, action, form, name='Third Promoter', minutes='7')
        self.post(self.owner, action, form, name='  morgan   LEE', minutes='5')
        fresh = self.desk(self.mma)
        rows = {row.h3.get_text(strip=True): row for row in fresh.select('#promoter-interview section')}
        self.assertEqual(set(rows), {'Someone Else', 'Morgan Lee', 'Third Promoter'})
        self.assertEqual(link, rows['Morgan Lee'].a['href'])
        self.assertEqual(len({row.a['href'] for row in rows.values()}), 3)
        self.assertEqual(len({row.textarea['id'] for row in rows.values()}), 3)
        for name, row in rows.items():
            path = urlsplit(row.a['href']).path
            self.assertEqual(row.select_one('[data-copy]')['data-copy'], row.textarea['id'])
            self.assertEqual(self.page(self.fighter, path).h2.get_text(strip=True), name)
            self.assertEqual(self.fighter.get(path.replace(self.mma, self.boxing), base_url=self.base).status_code, 404)
        selected = [row['value'] for row in fresh.select('[name=fighters]')]
        self.assertEqual(len(selected), 6)
        self.post(self.owner, f'/interview-desk/{self.mma}/invites', fresh, fighters=selected)
        with self.store.card(self.mma) as entries:
            self.assertEqual(len(entries), 9)
            self.assertEqual(entries['Morgan Lee', ''].interview_minutes, 6)

    def test_legacy_promoter_links_survive_new_invites_and_review_is_recipient_specific(self):
        slug = self.mma
        # Existing rows and signatures have no version field or numeric promoter ID.
        prior = Interview('Lee', '', interview_kind='promoter', interview_minutes=6,
                          invited_at='2026-01-01T10:00:00+00:00')
        with self.store.card(slug, write=True) as rows:
            rows['Lee', ''] = prior
        panel = self.desk(slug).select_one('#promoter-interview')
        old = urlsplit(panel.find('a', string='Open promoter view')['href']).path
        self.assertIn('/promoter/', old)
        self.post(self.owner, panel.form['action'], panel.form, name='Avery')
        otherdesk = self.desk(self.boxing).select_one('#promoter-interview form')
        self.post(self.owner, otherdesk['action'], otherdesk, name='Lee', minutes='7')
        other = self.app.test_client()
        current = self.desk(slug).select_one('#promoter-interview')
        new = urlsplit(next(row.a['href'] for row in current.select('section') if row.h3.text == 'Avery')).path
        self.assertEqual(self.page(self.fighter, old).h2.text, 'Lee')
        self.post(self.fighter, old, consent='yes')
        self.assertEqual(self.page(other, new).h2.text, 'Avery')
        self.post(other, new, consent='yes')
        self.assertEqual(self.fighter.get(old, base_url=self.base).status_code, 410)
        with self.store.card(slug, write=True) as entries:
            for item in entries.values():
                item.voice_session_id = 'test-' + item.fighter
        for client, name in ((self.fighter, 'Lee'), (other, 'Avery')):
            page = self.page(client, '/interview')
            self.assertIn(name, page.h1.text)
            self.post(client, '/interview', page, transcript=json.dumps([['Promoter', name + ' private answer']]))
        reviews = {row.h3.text: row.find('a', string='Review Promoter Preview')['href']
                   for row in self.desk(slug).select('#promoter-interview section')}
        self.assertEqual(len(set(reviews.values())), 2)
        for client, name, othername in ((self.fighter, 'Lee', 'Avery'), (other, 'Avery', 'Lee')):
            response = self.page(self.owner, reviews[name])
            self.assertIn(name + ' private answer', response.get_text())
            self.assertNotIn(othername + ' private answer', response.get_text())
            self.assertEqual(client.get(reviews[name], base_url=self.base).status_code, 403)
        legacy_review = f'/interview-desk/{slug}/promoter/review'
        self.assertEqual(self.owner.get(legacy_review, base_url=self.base).status_code, 302)
        self.assertEqual(self.post(self.owner, legacy_review, response, action='publish',
                                   title='ambiguous', body='ambiguous').status_code, 409)
        self.assertEqual(self.post(self.owner, reviews['Lee'], self.page(self.owner, reviews['Lee']),
                                   action='publish', title='Lee preview', body='Lee coverage.').status_code, 302)
        public = self.page(other, '/regional/events/' + slug)
        self.assertIn('Lee preview', public.get_text())
        self.assertNotIn('Avery private answer', public.get_text())

    def test_expired_promoter_can_renew_without_affecting_other_links(self):
        form = self.desk(self.mma).select_one('#promoter-interview form')
        for name in ('Avery', 'Café Lee'):
            self.post(self.owner, form['action'], form, name=name)
        def links():
            return {row.h3.text: urlsplit(row.a['href']).path
                    for row in self.desk(self.mma).select('#promoter-interview section') if row.a}
        old = links()
        with self.store.card(self.mma, write=True) as entries:
            entries['Café Lee', ''].expires = datetime.now(timezone.utc) - timedelta(minutes=1)
        self.assertEqual(self.fighter.get(old['Café Lee'], base_url=self.base).status_code, 410)
        self.post(self.owner, form['action'], form, name='CAFE\u0301  lee', minutes='7')
        new = links()
        self.assertEqual(set(new), set(old))
        self.assertEqual(new['Avery'], old['Avery'])
        self.assertNotEqual(new['Café Lee'], old['Café Lee'])
        self.assertEqual(self.fighter.get(old['Café Lee'], base_url=self.base).status_code, 404)
        self.assertIn('7 minutes', self.page(self.fighter, new['Café Lee']).get_text())

    def test_unconfirmed_card_and_temporarily_unavailable_research_allow_promoter_call(self):
        self.set_lineup(self.boxing, [])
        desk = self.desk(self.boxing)
        self.assertIn(self.boxing, [option['value'] for option in desk.select('#event option')])
        form = desk.select_one('#promoter-interview form')
        self.post(self.owner, form['action'], form, name='Morgan', minutes='5')
        path = urlsplit(self.desk(self.boxing).find('a', string='Open promoter view')['href']).path
        consent = self.page(self.fighter, path)
        with patch.object(self.store, 'brief_records', side_effect=sqlite3.OperationalError()), self.assertLogs(
                self.app.logger, 'WARNING'):
            self.assertEqual(self.post(self.fighter, path, consent, consent='yes').location, '/interview')
        voice = self.page(self.fighter, '/interview')
        busy = HTTPError('https://example.org', 429, 'busy', {}, BytesIO(b'{}'))
        with patch('interview_preview.create_voice_session', side_effect=busy), self.assertLogs(self.app.logger, 'WARNING'):
            self.assertEqual(self.post(self.fighter, '/interview/voice-session', voice, sdp='v=0').status_code, 429)
        self.assertIsNotNone(self.page(self.fighter, '/interview').select_one('#start-voice'))
        with patch.object(self.store, 'brief_records', side_effect=AssertionError('research fetched during call')), patch(
                'interview_preview.create_voice_session', return_value=('session', 'answer')) as connect, patch(
                'interview_preview.Timer'):
            result = self.post(self.fighter, '/interview/voice-session', voice, sdp='v=0')
            self.assertAlmostEqual(result.json['seconds_remaining'], 300, delta=2)
            self.assertIn('No confirmed bouts', connect.call_args.args[-1]['promoter_briefing'])
            self.assertEqual(self.post(self.fighter, '/interview/voice-session', voice, sdp='v=0').status_code, 409)
            connect.assert_called_once()

    def test_promoter_completes_a_timed_call_and_preview_appears_on_the_public_card(self):
        slug = self.boxing
        card = '/regional/events/' + slug
        desk = self.desk(slug)
        form = desk.select_one('#promoter-interview form')
        self.assertEqual(form.select_one('option[selected]')['value'], '6')
        self.assertIsNotNone(form.select_one('option[value="10"]'))
        self.assertEqual(form.button.get_text(strip=True), 'Create promoter invite')
        created = self.post(self.owner, form['action'], form, name='Casey Smith', minutes='10')
        self.assertIn(created.status_code, (302, 303))
        path = urlsplit(self.desk(slug).find('a', string='Open promoter view')['href']).path
        visitor = self.app.test_client()
        self.assertNotIn(path, str(self.page(visitor, card)))
        note = 'Both gyms trained in the school auditorium.'
        research = dict(fighter='First Fighter', opponent='Second Fighter', background=note,
                        verified_on='2026-01-01', questions=['Who else came from that gym?'],
                        sources=['https://example.org/source'])
        self.post(self.dot, '/fighter-briefs', action='submit', event=slug,
                  briefs=json.dumps(dict(event=slug, briefs=[research])))
        invite = self.page(self.fighter, path)
        self.assertIn('10 minutes', invite.get_text())
        self.assertIn('Promoter Preview', invite.get_text())
        notice = invite.select_one('[name=publication_notice]')['value']
        self.assertEqual(self.post(self.fighter, path, invite, consent='yes', publication_notice=notice).location,
                         '/interview')
        self.assertEqual(visitor.get(path, base_url=self.base).status_code, 410)
        interview = self.page(self.fighter, '/interview')
        self.assertEqual(interview.select_one('#voice-interview')['data-speaker'], 'Promoter')
        self.assertNotIn(note, str(interview))
        answer = BytesIO(b'{"session":{"id":"promoter-call"},"transport":{"sdp":"answer"}}')
        started = datetime.now(timezone.utc).timestamp()
        with patch('interview_voice.urlopen', return_value=answer) as provider, patch('interview_preview.Timer') as timer, patch(
                'interview_preview.time', return_value=started):
            connected = self.post(self.fighter, '/interview/voice-session', interview, sdp='v=0')
        self.assertEqual(connected.status_code, 200)
        remaining = connected.json['seconds_remaining']
        self.assertAlmostEqual(remaining, 600, delta=2)
        self.assertEqual(timer.call_args.args[0], remaining)
        self.assertEqual(timer.call_args.args[1].__name__, 'end_due_voice')
        self.assertEqual(timer.call_args.kwargs['args'], (slug, 'Casey Smith', '', 'promoter-call'))
        timer.return_value.start.assert_called_once_with()
        session_payload = json.loads(provider.call_args.args[0].data)['session']
        self.assertIn(note, str(session_payload['input']))
        self.assertIn('up to 10 minutes', session_payload['instructions'])
        sweep = self.app.extensions['end_overdue_voice_sessions']
        with patch('interview_preview.time', return_value=started + 599) as clock, patch(
                'interview_preview.hang_up', return_value=True) as hang_up:
            sweep()
            hang_up.assert_not_called()
            clock.return_value = started + 600
            sweep()
            hang_up.assert_called_once_with('test-voice', 'promoter-call')
        wrong_role = self.post(self.fighter, '/interview', interview, transcript=json.dumps([['Fighter', 'Hello']]))
        self.assertEqual(wrong_role.status_code, 400)
        question = 'What went into getting this event ready?'
        quote = 'The teams brought chairs from both gyms.'
        transcript = [['Interviewer', question], ['Promoter', quote + ' The volunteers took time off on Friday '
                       'to bring them in. The families can sit right next to the ring and cheer together.']]
        self.assertEqual(self.post(self.fighter, '/interview', interview, transcript=json.dumps(transcript)).status_code, 302)
        review = self.desk(slug).find('a', string='Review Promoter Preview')['href']
        self.assertEqual(visitor.get(review, base_url=self.base).status_code, 403)
        self.assertIn(question, self.page(self.owner, review).get_text())
        with self.store.card(slug) as entries:
            item = entries['Casey Smith', '']
            self.assertEqual(item.transcript, transcript)
            end = datetime.fromisoformat(item.drafted_at)
            due = datetime.fromisoformat(item.publish_after)
        self.assertEqual(due - end, timedelta(minutes=10))
        path = card + '/interviews/' + interview_article_key(item)
        current_bouts = [('First Fighter', 'Replacement Boxer'), self.bouts[1]]
        self.set_lineup(slug, current_bouts)
        feature = dict(decision='publish', headline='Two gyms make room at ringside',
                       matchups_mentioned=[list(current_bouts[0])], sections=[
                           dict(kind='paragraph', text='The teams pitched in to get the venue ready.'),
                           dict(kind='quote', text=quote),
                           dict(kind='paragraph', text='First Fighter meets Replacement Boxer on the card.')])
        tick = self.app.extensions['publish_scheduled_interviews']
        with patch('interview_articles.datetime', wraps=datetime) as clock, patch(
                'interview_articles.request_json', return_value=feature) as writer:
            clock.now.return_value = end + timedelta(seconds=2)
            tick()
            data = writer.call_args.args[3]
            self.assertEqual(data['confirmed_matchups'], [list(pair) for pair in current_bouts])
            self.assertNotIn(note, str(data))
            clock.now.return_value = due - timedelta(seconds=1)
            tick()
            self.assertEqual(visitor.get(path, base_url=self.base).status_code, 404)
            clock.now.return_value = due
            tick()
            writer.assert_called_once()
        article = self.page(visitor, path)
        self.assertEqual(article.h1.get_text(strip=True), feature['headline'])
        self.assertIn('Promoter Preview', article.get_text())
        self.assertIn(quote, article.get_text())
        self.assertNotIn(note, str(article))
        self.assertNotIn(question, str(article))
        public_card = self.page(visitor, card)
        self.assertIsNotNone(public_card.find('a', href=path))
        self.assertIn('Promoter Preview', public_card.get_text())

    def test_worker_retries_private_draft_then_holds_invented_quote(self):
        slug, pair = self.mma, self.bouts[0]
        now = datetime(2026, 12, 4, 20, tzinfo=timezone.utc)
        item = Interview(*pair, status='Draft ready', title='Private draft', body='Original notes.',
                         transcript=[['Fighter', 'We spent several rounds trying to get off the fence. The new drill meant we could reset after each attempt and try it on a fresh partner.']])
        queue_article(item, now)
        with self.store.card(slug, write=True) as entries:
            entries[pair] = item
        response = dict(decision='publish', headline='Camp story', sections=[
            dict(kind='paragraph', text='A drill from camp.'),
            dict(kind='quote', text='I knocked him out in the first round.'),
            dict(kind='paragraph', text='A second detail.')])
        def run(when):
            process_articles(self.store, 'test', 'test-model', lambda slug: brief_submission_cards(self.db).get(slug),
                             self.app.logger, clock=lambda: when)
        with patch('interview_articles.request_json', side_effect=[TimeoutError(), response]) as writer:
            with self.assertLogs(self.app.logger, 'WARNING'):
                run(now)
            run(now + timedelta(minutes=1))
            self.assertEqual(writer.call_count, 1)
            run(now + timedelta(minutes=2))
            run(now + timedelta(minutes=12))
            self.assertEqual(writer.call_count, 2)
        with self.store.card(slug) as entries:
            self.assertEqual(entries[pair].article_state, 'review')
            self.assertEqual(entries[pair].title, 'Private draft')
            self.assertIsNone(entries[pair].published_at)
