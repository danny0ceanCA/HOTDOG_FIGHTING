import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from bs4 import BeautifulSoup

from amateur_coverage import COVERAGE
from app import create_app
from interview_articles import write_feature
from interview_preview import register_interview_desk
from interview_storage import Interview, InterviewStore
from local_interview_store import LocalInterviewStore
from regional_corners import MATCHUP_QUESTION, QUESTION_HEADING
from regional_fixtures import hive_before_results


class BothCornersTests(unittest.TestCase):
    slug = 'battle-at-the-hive-5'
    red, blue = 'Jayden Allanach', 'Ryan Harwell'

    def test_only_published_quotes_from_current_pair_reach_the_event(self):
        temp = self.enterContext(TemporaryDirectory())
        app = create_app(Path(temp) / 'news.db', discussion_database_url='')
        store = InterviewStore('', COVERAGE)
        self.enterContext(patch('interview_preview.InterviewStore', return_value=store))
        with patch('interview_preview.settings', return_value=('', '')):
            register_interview_desk(app, '', 'owner')
        client = app.test_client()
        def corners():
            page = client.get('/regional/events/' + self.slug)
            self.assertEqual(page.status_code, 200)
            return BeautifulSoup(page.data, 'html.parser').select_one('.both-corners')

        solo = 'The work finally clicked during camp.'
        other = 'I have been putting in the hours.'
        a = Interview(self.red, self.blue, status='Published', title='Interview A', body='An intro.\n\n“' + solo + '”',
                      transcript=[('Interviewer', 'What happened in camp?'), ('Fighter', solo)])
        b = Interview(self.blue, self.red, status='Draft ready', title='Interview B', body=QUESTION_HEADING + '\n\n“' + other + '”',
                      transcript=[('Interviewer', MATCHUP_QUESTION), ('Fighter', other)])
        former = Interview(self.red, 'Someone Else', status='Published', body='“From the old matchup.”')
        with store.card(self.slug, write=True) as entries:
            for item in (a, b, former):
                entries[item.fighter, item.opponent] = item
        panel = corners()
        self.assertEqual([q.text for q in panel.select('blockquote')], ['“' + solo + '”'])
        self.assertEqual(panel.figcaption.text, self.red + '’s take')
        self.assertIsNone(panel.select_one('.corner-question'))
        self.assertEqual(client.get(panel.figure.a['href']).status_code, 200)
        with store.card(self.slug, write=True) as entries:
            entries[self.red, self.blue].body = QUESTION_HEADING + '\n\n“' + solo + '”'
            entries[self.blue, self.red].status = 'Published'
        # An editor's inserted heading cannot turn a different answer into a shared-question quote.
        self.assertIsNone(corners().select_one('.corner-question'))
        with store.card(self.slug, write=True) as entries:
            entries[self.red, self.blue].transcript[0] = ('Interviewer', MATCHUP_QUESTION)
        with hive_before_results():
            panel = corners()
            self.assertEqual(panel.select_one('.corner-question').text, MATCHUP_QUESTION)
            self.assertEqual([q.text for q in panel.select('blockquote')], ['“' + solo + '”', '“' + other + '”'])
        # The final results swapped corners. Each quotation must follow its fighter.
        panel = corners()
        self.assertEqual([(figure.figcaption.text, figure.blockquote.text) for figure in panel.select('figure')],
                         [(self.blue + '’s take', '“' + other + '”'), (self.red + '’s take', '“' + solo + '”')])
        for link in panel.select('figure a'):
            self.assertEqual(client.get(link['href']).status_code, 200)
        with store.card(self.slug, write=True) as entries:
            entries[self.red, self.blue].status = 'Draft ready'
            entries[self.blue, self.red].interview_kind = 'promoter'
        self.assertIsNone(corners())

    def test_local_store_confirms_edited_and_legacy_quotes_without_returning_source_turns(self):
        temp = self.enterContext(TemporaryDirectory())
        store = LocalInterviewStore(Path(temp) / 'desk.sqlite', COVERAGE)
        pair = (self.red, self.blue)
        with store.card(self.slug, write=True) as entries:
            entries[pair] = Interview(*pair, status='Published', body='“Wrong attribution.”\n\n“Actual words.”',
                                      transcript=[['Interviewer', 'Wrong attribution.'], ['Fighter', 'Actual words.']])
        [(_, public)] = store.publications(self.slug, with_corners=True)
        self.assertEqual((public.corner_quote, public.corner_answered), ('Actual words.', False))
        self.assertFalse(hasattr(public, 'transcript'))
        self.assertEqual(store.publications(with_corners=True)[0][1].corner_quote, '')
        with store.card(self.slug, write=True) as entries:
            entries[pair].body = '“Entirely editor-added quote.”'
        self.assertEqual(store.publications(self.slug, with_corners=True)[0][1].corner_quote, '')

    def test_writer_marks_only_a_quote_from_the_answer_to_the_shared_question(self):
        answer = 'How much work I put in behind the scenes.'
        other = 'I commute before sunrise.'
        item = Interview(self.red, self.blue, transcript=[
            ('Interviewer', MATCHUP_QUESTION), ('Fighter', answer),
            ('Interviewer', 'How do you fit it in?'),
            ('Fighter', other + ' I get everything together the night before and my whole family helps me make the schedule work.'),
        ])
        event = dict(title='A test card', bouts=[(self.red, self.blue, None, None)])
        for quote, marked in ((answer, True), (other, False)):
            feature = dict(decision='publish', headline='Early mornings', sections=[
                dict(kind='paragraph', text='The fighter describes a busy schedule.'),
                dict(kind='heading', text=MATCHUP_QUESTION), dict(kind='quote', text=quote),
                dict(kind='paragraph', text='It takes planning to fit everything in.'),
            ])
            with self.subTest(quote=quote), patch('interview_articles.request_json', return_value=feature):
                body = write_feature('key', 'model', self.slug, event, item)[1]
                self.assertEqual(body.count(QUESTION_HEADING), int(marked))
