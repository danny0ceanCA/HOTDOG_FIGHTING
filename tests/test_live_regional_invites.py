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
from interview_preview import COACH_NUMBER, enable_production_interview_desk, fighter_pair_guard, interview_article_key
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

    def test_camo_roster_survives_registry_scan_and_refreshes_both_routes(self):
        from nationwide import NationwideStore, process_one, scan
        from interview_storage import FighterBrief

        slug = 'mma-559-fights-130-mun6f9ok'
        card = COVERAGE[slug]
        registry = card['lineup_sources'][0][1]
        listing = (f'<table><tr><td>01/08/2027</td><td>MMA</td>'
                   f'<td><a href="{registry}">559 Fights 130 "Perez vs. Arroyo"</a></td></tr></table>')
        detail = '<table><tr><th>Location:</th><td>Visalia, California United States</td></tr></table>'
        calendar = [dict(url=card['official_url'], name=card['title'], date=card['date'],
                         source='CAMO bout card', venue=card['venue'])]
        regional = NationwideStore(self.db.with_name('nationwide.db'), sqlite=True)
        regional.initialize()
        self.app.extensions['nationwide'] = regional
        now = datetime(2026, 12, 29, 18, tzinfo=timezone.utc)
        stamp = int(now.timestamp())
        with patch('nationwide.fetch_camo_calendar', return_value=calendar), \
                patch('nationwide.fetch_html', side_effect=[listing, detail]), \
                patch('nationwide.time', return_value=stamp):
            for source in ('camo', 'combat-registry'):
                scan(regional, today=now.date(), only_source=source)
        self.assertEqual(regional.card(slug)[1]['url'], card['official_url'])
        form = '/fighter-briefs?event=' + slug
        public = '/regional/events/' + slug
        self.assertEqual(self.dot.get(form).status_code, 404)

        def refresh(hours, pairs):
            html = '<h1>559 Fights 130</h1><h2>Bout Card</h2>' + ''.join(
                f'<div data-slot="card"><p>Bout {i}</p><p title="Red Corner">{red}</p>'
                f'<p title="Blue Corner">{blue}</p></div>' for i, (red, blue) in enumerate(pairs, 1))
            with patch('amateur_events.fetch_html', return_value=html), \
                    patch.dict(os.environ, NATIONWIDE_AUTO_PUBLISH='0'):
                self.assertTrue(process_one(regional, now=stamp + hours * 3600, briefs=self.store))

        refresh(0, self.bouts)
        self.assertIn('First Fighter vs. Second Fighter', self.page(self.dot, form).get_text(' ', strip=True))
        brief = FighterBrief('Second Fighter', 'Private notes', now.date())
        self.store.submit_briefs(slug, {'First Fighter': brief})
        refresh(4, [('First Fighter', 'New Opponent'), ('Ezra Garber', 'Jonathan Hernandez')])
        for client, path in [(self.fighter, public), (self.dot, form)]:
            text = self.page(client, path).get_text(' ', strip=True)
            self.assertIn('Ezra Garber vs. Jonathan Hernandez', text)
            self.assertIn('First Fighter vs. New Opponent', text)
            self.assertNotIn('First Fighter vs. Second Fighter', text)
            self.assertNotIn('Private notes', text)
        self.assertEqual(self.store.stored_briefs(slug)['First Fighter'], brief)
        self.assertFalse(self.store.briefs(slug, {'First Fighter': 'New Opponent'}))
        earlier = regional.research(f'camo-lineup:{slug}:{stamp + 4 * 3600}')[1]
        self.assertEqual([(row['red'], row['blue']) for row in earlier], self.bouts)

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
        # A recorded connection is authoritative even if an old row lacks its start flag.
        with patch('interview_preview.create_voice_session') as provider:
            self.assertEqual(self.post(self.fighter, '/interview/voice-session', voice, sdp='v=0').status_code, 409)
            provider.assert_not_called()
        quote = 'My coach put me on the fence at the end of the round.'
        transcript = [['Interviewer', 'Private interview question.'], ['Fighter', quote + ' I had to get out before the bell and then repeat it with a fresh partner. We did that all week.']]
        checkpoint = voice.select_one('#voice-submission')['data-checkpoint-url']
        partial = [transcript[0], ['Fighter', quote]]
        self.assertEqual(self.post(self.fighter, checkpoint, voice, transcript=json.dumps(partial),
                                   sequence='6').status_code, 204)
        with self.store.card(slug) as entries:
            self.assertEqual(entries[pair].transcript, partial)
            self.assertEqual(entries[pair].status, 'In progress')
            self.assertIsNone(entries[pair].publish_after)
        self.assertEqual(self.post(self.fighter, '/interview', voice, transcript=json.dumps(transcript),
                                   sequence='10').status_code, 302)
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

    def test_substitution_after_consent_blocks_voice_but_reordering_keeps_the_original_claim(self):
        slug, pair = self.mma, self.bouts[0]
        self.invite(slug, self.desk(slug))
        path = urlsplit(self.desk(slug).find('a', string='Open fighter view')['href']).path
        self.post(self.fighter, path, consent='yes')
        voice = self.page(self.fighter, '/interview')
        replacement = (pair[0], 'Late Replacement')
        with self.store.card(slug, write=True) as entries:
            other_corner = Interview(*pair[::-1], status='Draft ready', transcript=[['Fighter', 'My own answers.']],
                                     title='From the other corner', body='Their draft.')
            entries[pair[::-1]] = other_corner
            original_nonce = entries[pair].nonce

        self.set_lineup(slug, [replacement, self.bouts[1]])
        with patch.object(self.store, 'briefs', wraps=self.store.briefs) as briefs, \
                patch('interview_preview.create_voice_session', return_value=('stale-call', 'answer')) as provider, \
                patch('interview_preview.Timer'):
            blocked = self.post(self.fighter, '/interview/voice-session', voice, sdp='v=0')
            self.assertEqual(blocked.status_code, 410)
            self.assertIn('matchup', blocked.get_json()['error'])
            briefs.assert_not_called()
            provider.assert_not_called()
        with self.store.card(slug) as entries:
            self.assertEqual(entries[pair].nonce, original_nonce)
            self.assertFalse(entries[pair].voice_start_requested)
            self.assertEqual(entries[pair[::-1]], other_corner)
            self.assertNotIn(replacement, entries)

        self.set_lineup(slug, [self.bouts[1], pair[::-1]])
        with patch('interview_preview.create_voice_session', return_value=('call-id', 'answer')) as provider, \
                patch('interview_preview.Timer'):
            self.assertEqual(self.post(self.fighter, '/interview/voice-session', voice, sdp='v=0').status_code, 200)
            self.assertEqual(provider.call_args.args[2:4], pair)

    def test_recovered_fighter_answers_stay_with_the_original_bout_in_editorial_review(self):
        slug, original = self.mma, self.bouts[0]
        self.invite(slug, self.desk(slug))
        link = urlsplit(self.desk(slug).find('a', string='Open fighter view')['href']).path
        self.post(self.fighter, link, consent='yes', publication_notice='auto-v1')
        voice = self.page(self.fighter, '/interview')
        with patch('interview_preview.create_voice_session', return_value=('recorded-call', 'answer')), \
                patch('interview_preview.Timer'):
            self.assertEqual(self.post(self.fighter, '/interview/voice-session', voice, sdp='v=0').status_code, 200)
        turns = [['Fighter', 'Our whole gym has been coming in early for this camp.']]
        answers = dict(transcript=json.dumps(turns), sequence=1)
        self.assertEqual(self.post(self.fighter, '/interview/checkpoint', voice, **answers).status_code, 204)
        replacement = (original[0], 'Replacement Fighter')
        self.set_lineup(slug, [replacement, self.bouts[1]])
        recovered = self.fighter.get(link, base_url=self.base, follow_redirects=True)
        self.assertEqual(recovered.status_code, 200)
        form = BeautifulSoup(recovered.data, 'html.parser').select_one('#voice-submission')
        self.assertEqual(self.post(self.fighter, '/interview', form, **answers).location, '/interview/thanks')
        with patch('interview_articles.request_json') as writer:
            self.app.extensions['publish_scheduled_interviews']()
            writer.assert_not_called()
        with self.store.card(slug) as entries:
            self.assertNotIn(replacement, entries)
            saved = entries[original]
            self.assertEqual((saved.status, saved.article_state, saved.transcript), ('Draft ready', 'review', turns))
        self.assertFalse(self.store.publications(slug))

    def test_replaced_matchup_cannot_create_an_invite_from_old_owner_form(self):
        old = self.desk(self.mma)
        self.set_lineup(self.mma, [('First Fighter', 'New Opponent')])
        self.invite(self.mma, old)
        with self.store.card(self.mma) as entries:
            self.assertFalse(entries)
        self.assertIn(self.invite(self.mma, self.desk(self.mma)).status_code, (302, 303))
        with self.store.card(self.mma) as entries:
            self.assertEqual(set(entries), {('First Fighter', 'New Opponent')})

    def test_unconfirmed_bouts_cannot_issue_invites_or_use_interview_spots(self):
        slug = self.boxing
        self.set_lineup(slug, [('Open Entry', 'TBD'), self.bouts[0], ('Semifinalist', 'Winner of Bout 2')])
        desk = self.desk(slug)
        rows = {row['data-name']: row for row in desk.select('[data-fighter-row]')}
        known_number = rows[self.bouts[0][0]].select_one('[name=fighters]')['value']
        self.assertIn('Bout 2', rows[self.bouts[0][0]].get_text())
        for name in ('Open Entry', 'TBD', 'Semifinalist', 'Winner of Bout 2'):
            row = rows[name]
            self.assertIn('Awaiting confirmed matchup', row.get_text())
            self.assertFalse(row.select('[name=fighters], .dr-corner form'))
            number = row['id'].removeprefix('fighter-')
            self.post(self.owner, f'/interview-desk/{slug}/invites', desk, fighters=[known_number, number])
            refused = self.post(self.owner, f'/interview-desk/{slug}/coach-invite', desk,
                                fighter=number, pair=fighter_pair_guard(name, row['data-opponent']), name='Casey')
            self.assertEqual(refused.status_code, 409)
        with self.store.card(slug) as entries:
            self.assertFalse(entries)
        self.invite(slug, desk)
        with self.store.card(slug) as entries:
            self.assertEqual(set(entries), {self.bouts[0]})

    def test_legacy_placeholder_invites_cannot_be_shared_replaced_redeemed_or_started(self):
        slug, pair = self.boxing, ('Waiting Fighter', 'TBD')
        self.set_lineup(slug, [pair, self.bouts[0]])
        fighter = Interview(*pair)
        coach = Interview(*pair, interview_kind='coach', coach_name='Alex')
        story = Interview(*pair[::-1], status='Published', title='Archived interview', body='The original story.',
                          published_at='2026-12-04T20:00:00+00:00')
        with self.store.card(slug, write=True) as entries:
            for item in (fighter, coach, story):
                entries[item.storage_pair] = item
        desk = self.desk(slug)
        row = desk.select_one('[data-name="Waiting Fighter"]')
        number = int(row['id'].removeprefix('fighter-'))
        self.assertFalse(row.select('a[href*="/interview-invite/"], [data-copy]'))
        with self.app.test_request_context(base_url=self.base):
            context = {}
            self.app.update_template_context(context)
            links = [urlsplit(context['interview_invite_url'](slug, slot, item)).path
                     for slot, item in [(number, fighter), (COACH_NUMBER, coach)]]
        for item, path in zip((fighter, coach), links):
            self.assertIn(self.fighter.get(path, base_url=self.base).status_code, (404, 410))
            self.assertIn(self.post(self.owner, path, desk, consent='yes').status_code, (404, 410))
            replaced = self.post(self.owner, f'/interview-desk/{slug}/manage-invite', desk,
                                 fighter=item.storage_pair[0], opponent=item.storage_pair[1],
                                 action='replace', version=hashlib.sha256(item.nonce.encode()).hexdigest())
            self.assertEqual(replaced.status_code, 409)
            with self.store.card(slug, write=True) as entries:
                self.assertEqual(entries[item.storage_pair].status, 'Invited')
                entries[item.storage_pair].status = 'In progress'
            # This guest consented to an old link before the invite rules changed.
            with self.fighter.session_transaction(base_url=self.base) as session:
                session['csrf'] = 'legacy-browser'
                session['fighter_interview'] = [slug, *item.storage_pair, item.nonce]
            voice = self.page(self.fighter, '/interview')
            with patch('interview_preview.create_voice_session') as provider:
                self.assertEqual(self.post(self.fighter, '/interview/voice-session', voice, sdp='v=0').status_code, 410)
                provider.assert_not_called()
        published_row = desk.select_one('[data-name="TBD"]')
        editor = self.page(self.owner, published_row.find('a', string='Edit article')['href'])
        self.assertEqual(editor.select_one('[name=title]')['value'], story.title)
        public = published_row.select_one('a[href*="/interviews/"]')['href']
        self.assertEqual(self.page(self.fighter, public).h1.get_text(strip=True), story.title)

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

    def test_writer_outage_preserves_queue_and_owner_can_retry_exhausted_job_once(self):
        slug, pair = self.mma, self.bouts[0]
        submitted = datetime.now(timezone.utc) - timedelta(minutes=20)
        quote = 'We worked the same drill every Tuesday.'
        item = Interview(*pair, status='Draft ready', auto_publish_consent=True, title='Private draft',
                         body='Original notes.', transcript=[['Fighter', quote + ' We stayed afterward and practiced '
                         'again until the whole team could get through the round without having to stop and reset.']])
        queue_article(item, submitted)
        with self.store.card(slug, write=True) as entries:
            entries[pair] = item
        event = dict(title='Test MMA', bouts=[(*p, None, None) for p in self.bouts])
        def run(key, when):
            process_articles(self.store, key, 'test-model', lambda _: event, self.app.logger, clock=lambda: when)

        with patch('interview_articles.request_json', side_effect=TimeoutError()) as writer:
            run('', submitted)
            writer.assert_not_called()
            with self.store.card(slug) as entries:
                self.assertEqual((entries[pair].article_state, entries[pair].article_attempts), ('queued', 0))
            with self.assertLogs(self.app.logger, 'WARNING'):
                for minutes in (0, 2, 4, 6, 10):
                    run('restored-key', submitted + timedelta(minutes=minutes))
            self.assertEqual(writer.call_count, 3)
        review = self.desk(slug).find('a', string='Review draft')['href']
        form = self.page(self.owner, review)
        self.assertIsNotNone(form.find('button', value='retry-writer'))
        revision = form.select_one('[name=revision]')['value']
        self.assertEqual(self.post(self.owner, review, form, revision=revision, action='retry-writer').status_code, 302)
        self.assertEqual(self.post(self.owner, review, form, revision=revision, action='retry-writer').status_code, 409)
        with self.store.card(slug) as entries:
            current = entries[pair]
            self.assertEqual((current.article_state, current.article_attempts, current.publish_after),
                             ('queued', 0, item.publish_after))
            self.assertEqual(current.transcript, item.transcript)
        feature = dict(decision='publish', headline='Tuesday rounds', sections=[
            dict(kind='paragraph', text='The fighter described practice with the team.'),
            dict(kind='quote', text=quote), dict(kind='paragraph', text='Training continued after the session.')])
        with patch('interview_articles.request_json', return_value=feature) as writer:
            when = datetime.now(timezone.utc)
            run('restored-key', when)
            # A credential rotation during the final wait cannot block a validated, already-written story.
            run('', when + timedelta(seconds=15))
            writer.assert_called_once()
        self.assertEqual([a.title for _, a in self.store.publications(slug)], ['Tuesday rounds'])

    def test_old_zero_attempt_outage_is_retryable_but_editorial_and_no_consent_holds_stay_private(self):
        slug, pair = self.mma, self.bouts[0]
        submitted = datetime.now(timezone.utc)
        item = Interview(*pair, status='Draft ready', title='Original', body='Private notes', article_state='review',
                         publish_after=(submitted + timedelta(minutes=10)).isoformat())
        for attempts, consent, when, eligible in ((1, True, submitted, False), (0, False, submitted, False),
                (0, True, submitted + timedelta(minutes=10), False), (0, True, submitted, True)):
            with self.subTest(attempts=attempts, consent=consent, when=when):
                item.article_run_after = when.isoformat()
                item.article_attempts, item.auto_publish_consent = attempts, consent
                with self.store.card(slug, write=True) as entries:
                    entries[pair] = item
                review = self.desk(slug).find('a', string='Review draft')['href']
                form = self.page(self.owner, review)
                self.assertEqual(bool(form.find('button', value='retry-writer')), eligible)
                retry = self.post(self.owner, review, form, action='retry-writer',
                                  revision=form.select_one('[name=revision]')['value'])
                self.assertEqual(retry.status_code, 302 if eligible else 409)
                self.assertEqual(self.store.publications(slug), [])

    def test_live_row_can_rotate_and_revoke_only_the_selected_invite(self):
        slug, pair = self.mma, self.bouts[0]
        fighter = Interview(*pair)
        coach = Interview(*pair, interview_kind='coach', coach_name='Casey Rivera')
        with self.store.card(slug, write=True) as entries:
            for item in (fighter, coach):
                entries[item.storage_pair] = item

        def controls():
            row = self.desk(slug).select_one('[data-name="First Fighter"]')
            box = row.select_one('.dr-coach-record')
            form = box.select_one('form[action$="/manage-invite"]')
            fields = {el['name']: el['value'] for el in form.select('input')}
            return (form['action'], fields, urlsplit(box.find('a', string='Open coach view')['href']).path,
                    urlsplit(row.find('a', string='Open fighter view')['href']).path)

        path, before, old_invite, fighter_invite = controls()
        self.assertEqual(self.owner.post(path, data=dict(before, csrf='', action='replace'),
                                         base_url=self.base).status_code, 400)
        dot_csrf = self.page(self.dot, '/fighter-briefs').select_one('[name=csrf]')['value']
        self.assertEqual(self.dot.post(path, data=dict(before, csrf=dot_csrf, action='revoke'),
                                       base_url=self.base).status_code, 403)
        self.assertEqual(self.owner.post(path, data=dict(before, action='replace'), base_url=self.base).status_code, 303)
        _, after, new_invite, fighter_after = controls()
        self.assertEqual(fighter_invite, fighter_after)
        self.assertNotEqual(old_invite, new_invite)
        self.assertEqual(self.fighter.get(old_invite, base_url=self.base).status_code, 404)
        self.assertEqual(self.owner.post(path, data=dict(before, action='revoke'), base_url=self.base).status_code, 409)
        self.assertEqual(self.fighter.get(new_invite, base_url=self.base).status_code, 200)
        self.set_lineup(slug, [self.bouts[1]])
        previous = self.desk(slug).select_one('#previous-matchups')
        self.assertEqual(len(previous.select('button[value=revoke]')), 2)
        self.assertFalse(previous.select('button[value=replace]'))
        self.assertEqual(self.owner.post(path, data=dict(after, action='replace'), base_url=self.base).status_code, 409)
        self.assertEqual(self.owner.post(path, data=dict(after, action='revoke'), base_url=self.base).status_code, 303)
        self.set_lineup(slug, self.bouts)
        self.assertEqual(self.fighter.get(new_invite, base_url=self.base).status_code, 410)
        self.assertEqual(self.fighter.get(fighter_invite, base_url=self.base).status_code, 200)
        brief_link = self.desk(slug).select_one('[data-name="First Fighter"] a[href*="/brief"]')['href']
        self.assertEqual(self.owner.get(brief_link, base_url=self.base).status_code, 200)
        self.assertEqual(self.fighter.get(brief_link, base_url=self.base).status_code, 403)

    def test_live_owner_can_release_an_abandoned_claim_without_ending_or_erasing_a_started_call(self):
        slug, pair = self.mma, self.bouts[0]
        with self.store.card(slug, write=True) as entries:
            coach = Interview(*pair, interview_kind='coach', coach_name='Casey Rivera')
            entries[coach.storage_pair] = coach
        box = self.desk(slug).select_one('.dr-coach-record')
        link = urlsplit(box.find('a', string='Open coach view')['href']).path
        self.post(self.fighter, link, consent='yes')
        self.set_lineup(slug, [self.bouts[1]])
        previous = self.desk(slug).select_one('#previous-matchups')
        form = previous.select_one('form[action$="/voice-control"]')
        fields = {el['name']: el['value'] for el in form.select('input')}
        path = form['action']
        for field, value in [('voice_start_requested', True), ('voice_session_id', 'connected'),
                             ('transcript', [['Coach', 'A saved answer.']])]:
            with self.subTest(field=field):
                with self.store.card(slug, write=True) as entries:
                    setattr(entries[coach.storage_pair], field, value)
                response = self.owner.post(path, data=dict(fields, action='release'), base_url=self.base)
                self.assertEqual(response.status_code, 409)
                with self.store.card(slug, write=True) as entries:
                    saved = entries[coach.storage_pair]
                    self.assertIsNone(saved.revoked_at)
                    self.assertEqual(getattr(saved, field), value)
                    setattr(saved, field, getattr(coach, field))
        self.assertEqual(self.owner.post(path, data=dict(fields, action='release'), base_url=self.base).status_code, 302)
        self.assertEqual(self.fighter.get('/interview', base_url=self.base).status_code, 410)
        self.set_lineup(slug, self.bouts)
        row = self.desk(slug).select_one('[data-name="First Fighter"]')
        self.assertIn('Invite revoked', row.select_one('.dr-coach-record').get_text())
        self.assertEqual(self.desk(slug).select_one('#bulk-invites')['data-available'], '6')
        invite_form = row.select_one('.dr-coach-form form')
        invite_data = {el['name']: el['value'] for el in invite_form.select('input[type=hidden]')}
        self.owner.post(invite_form['action'], data=dict(invite_data, name=coach.coach_name), base_url=self.base)
        new_link = self.desk(slug).select_one('.dr-coach-record').find('a', string='Open coach view')['href']
        self.assertEqual(self.fighter.get(link, base_url=self.base).status_code, 404)
        self.assertEqual(self.fighter.get(new_link, base_url=self.base).status_code, 200)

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
