import json
from io import BytesIO
from unittest import TestCase
from unittest.mock import patch

from interview_voice import create_voice_session


class StandaloneVoiceTests(TestCase):
    def test_missing_answer_preserves_the_provider_id_for_cleanup(self):
        demo = dict(interview_kind='demo', title='Fierce FC 55')
        with patch('interview_voice.urlopen', return_value=BytesIO(b'{"session":{"id":"unfinished-demo"}}')):
            self.assertEqual(create_voice_session('test', 'offer', 'Zack', '', demo), ('unfinished-demo', None))

    def test_guest_is_interviewed_about_the_topic_without_a_matchup_or_card(self):
        interview = dict(interview_kind='standalone', guest_role='Ringside photographer',
                         topic='Documenting a gym across three generations', voice_minutes=37)
        result = BytesIO(b'{"session":{"id":"interview"},"transport":{"sdp":"answer"}}')
        with patch('interview_voice.urlopen', return_value=result) as connect:
            create_voice_session('test', 'offer', 'Rae', '', interview)
        session = json.loads(connect.call_args.args[0].data)['session']
        background, greeting = session['input']
        self.assertEqual(background['role'], 'user')
        self.assertEqual(json.loads(background['content'][0]['text']),
                         {'guest': 'Rae', 'role': interview['guest_role'], 'topic': interview['topic']})
        self.assertIn('up to 37 minutes', session['instructions'])
        self.assertEqual(greeting['role'], 'developer')
        self.assertIn('opening question about the topic', greeting['content'][0]['text'])
        self.assertEqual(session['client']['data_channel']['allowed_server_events'], [
            {'type': 'session.input_transcript.delta'}, {'type': 'session.output_transcript.delta'},
        ])
