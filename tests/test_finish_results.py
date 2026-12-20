from unittest import TestCase
from unittest.mock import patch

from finish_results import read_results


IDENTITY = '570c64b8-7fe2-4407-bda8-ff047747e001'
REGISTRY = f'https://combatreg.com/events/Local-Fights-2:{IDENTITY}'
CAMO = 'https://camomma.org/events/local-fights-2-example'
WIN = "Second Fighter defeated First Fighter by Submission (D'arce Choke) at 01:12 of Round 2"
HEADER = f'''<title>Local Fights 2 MMA Event Results</title>
<link rel="canonical" href="{REGISTRY}">
<table><tr><th>Name:</th><td>Local Fights 2</td></tr>
<tr><th>Date/Time:</th><td>December 12, 2026 7:00 PM +00:00</td></tr>
<tr><th>Location:</th><td>Local Arena, Sacramento, California United States</td></tr></table>'''


def registry_row(text):
    return f'''<div class="event--basic-fight">
    <a href="/fighters/a">First Fighter</a><a href="/fighters/b">Second Fighter</a>
    <div class="col-sm-10">{text}</div></div>'''


class FinishResultsTests(TestCase):
    card = dict(name='Local Fights 2', date='2026-12-12', state='ca', category='mma', venue='Local Arena')

    def sheet(self, html, url=REGISTRY, **options):
        return read_results('local', dict(self.card, url=url, results_html={url: html}, **options))

    @patch('finish_results.fetch_html')
    def test_reuse_registry_document_and_count_complete_sheet(self, fetch):
        html = HEADER + registry_row(WIN) + '<aside>' + registry_row('TBD') + '</aside>'
        report = self.sheet(html)
        fetch.assert_not_called()
        self.assertTrue(report['complete'])
        self.assertEqual(report['bouts'], [
            dict(winner='Second Fighter', loser='First Fighter', method="Submission (D'arce Choke)",
                 round=2, time='01:12')])
        self.assertEqual(report['url'], REGISTRY)
        self.assertIsNotNone(self.sheet(html.replace('MMA Event', 'Boxing Event'), category='boxing'))
        self.assertIsNone(self.sheet(html, category='boxing'))

    def test_registry_rejects_wrong_event_and_incomplete_or_disputed_results(self):
        html = HEADER + registry_row(WIN)
        for wrong in (html.replace(IDENTITY, IDENTITY[:-1] + '3'), html.replace('12, 2026', '11, 2026'),
                      html.replace('Sacramento, California', 'Las Vegas, Nevada'),
                      html.replace('Local Fights 2', 'Local Fights 22', 1),
                      html.replace('Local Fights 2', 'Local Fights 22'), html.replace('MMA Event', 'Hybrid Event')):
            self.assertIsNone(self.sheet(wrong))
        for text in (WIN.replace('First Fighter', 'Someone Else'), WIN.replace('01:12', '01:65'),
                     'Fight is scheduled for 5 rounds.', 'Draw', 'Result pending', 'No Contest'):
            self.assertIsNone(self.sheet(HEADER + registry_row(text)))
            self.assertFalse(self.sheet(html + registry_row(text))['complete'])
        self.assertIsNone(self.sheet(html + registry_row(WIN.replace('01:12', '02:15'))))
        self.assertIsNone(self.sheet(html.replace('class="event--basic-fight">', 'class="event--basic-fight">Boxing ')))
        self.assertIsNone(self.sheet(html, sport_label='MMA and kickboxing'))

    @patch('finish_results.fetch_html')
    def test_unknown_sources_and_national_events_skip_requests(self, fetch):
        for url in ('https://combatreg.com.attacker.test/events/ex', 'http://camomma.org/events/test',
                    'https://combatreg.com/events/upcoming', 'https://camomma.org/events/a/b'):
            self.assertIsNone(read_results('local', dict(self.card, url=url)))
        self.assertIsNone(read_results('registry-other', dict(self.card, url=REGISTRY)))
        self.assertIsNone(read_results('national', dict(self.card, name='UFC Fight Night', url=REGISTRY)))
        fetch.assert_not_called()

    @patch('finish_results.fetch_html', side_effect=OSError)
    def test_matching_cached_recap_is_partial_during_source_outage(self, fetch):
        recap = dict(type='Recap', title='Local Fights 2 results', published_on='2026-12-13',
                     body='Combat Registry has posted the following bout results.\n\n' + WIN,
                     sources=[('Results', REGISTRY)])
        card = dict(self.card, url=REGISTRY, recap=recap)
        report = read_results('local', card)
        self.assertFalse(report['complete'])
        self.assertEqual(report['bouts'][0]['winner'], 'Second Fighter')
        self.assertIsNone(read_results('local', dict(card, date='2026-11-01')))
        self.assertIsNone(self.sheet(HEADER + registry_row('TBD'), recap=recap))

    def test_camo_requires_exact_completed_card_and_explicit_winner(self):
        html = '''<div><span data-slot="badge">completed</span><span data-slot="badge">amateur</span>
            <h1>Local Fights 2</h1></div><p>When</p><p>Saturday, December 12, 2026</p>
            <h2>Bout Card</h2><div data-slot="card">
            <a href="/fighters/aa"><p title="Red Corner">First Fighter</p></a>
            <div><p>Bout 1</p><p>185 lbs · 3 × 2:00</p><p>TKO</p><p>R2 · 1:44</p></div>
            <a href="/fighters/bb"><span> Winner</span><p title="Blue Corner">Second Fighter</p></a></div>'''
        report = self.sheet(html, CAMO)
        self.assertTrue(report['complete'])
        self.assertEqual(report['bouts'], [
            dict(winner='Second Fighter', loser='First Fighter', method='TKO', round=2, time='1:44')])
        for wrong in (html.replace('Winner', 'Draw'), html.replace('TKO', 'VS'), html.replace('completed', 'pending'),
                      html.replace('First Fighter', 'TBD'), html.replace('12, 2026', '13, 2026')):
            self.assertIsNone(self.sheet(wrong, CAMO))
        self.assertFalse(self.sheet(html.replace('amateur', 'pro_am'), CAMO)['complete'])
