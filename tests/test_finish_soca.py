from datetime import date
from unittest import TestCase
from unittest.mock import patch

from finish_feeds import read_feed
from finish_soca import INDEX, discover, read_sheet


URL = 'https://socafights.com/closing-out-the-year-strong/'
DAY = '2026-12-11'
POST = f'''<meta property="og:url" content="{URL}">
<div class="single-post-hero-meta"><time datetime="{DAY}T10:52:14-08:00"></time></div>
<article><div class="post-content">
<p>Fight Club OC closed out 2026 with six bouts at the Hangar at the OC Fair &amp; Events Center
in Costa Mesa, CA on December&nbsp;10th.</p>
<p>Starting the evening was a 4 round contest between Sebastian Terteryan 3-0 (2 KO)
and Cristian Perez Hernandez 12-7-1 (7 KOs). Hernandez went down for the count.</p>
<p>Sticking with boxing, Keith Berry 3-4-1 battled Mukater Katulusi 1-0.
Katulusi was rewarded for his efforts with a decision over Berry.</p>
<p>Nikolai Terteryan 5-0 (5 KOs) battled Brian Damian Chavez 15-10 in a 6 round contest.
In the second round Terteryan dropped Chavez and the ref counted him out.</p>
<p>Moving into MMA Santa Ana’s Miguel Ceja 4-5 took on Los Angeles’s Jesse Velazquez 1-3.
Ceja took it to earn a decision.</p>
<p>A 6 round bout. Raymon Rivas 4-1-1 (3 KOs) took on Bryan Albarran 6-2-1.
It ended up being a draw.</p>
<p>Closing out the night was a 6 round boxing match. Jordan Fuentes 9-0 (3 KOs)
vs. Erick Nogueda Araujo 11-4-1. Fuentes finished him off in the first round.</p>
<p>Fight Club OC returns to Costa Mesa on February 11th.</p>
</div></article>'''


class SocaResultsTests(TestCase):
    def test_news_publication_window_and_safe_pagination(self):
        def link(day, href=URL):
            return f'<a class="post-card-link" href="{href}"><time datetime="{day}"></time></a>'

        pages = {
            INDEX: (link('2026-12-18') + link(DAY, 'https://wrong.test/results/')
                    + f'<a class="next page-numbers" href="{INDEX}page/2/">Next</a>').encode(),
            INDEX + 'page/2/': (link(DAY) + link(DAY) + link('2026-12-09')
                                + '<a class="next page-numbers" href="https://wrong.test/">Next</a>').encode(),
        }
        show = date(2026, 12, 10)
        self.assertEqual(list(discover(show, show, pages.__getitem__)), [(DAY, URL)])

    def test_only_explicit_classes_and_levels(self):
        text = POST.replace('4 round contest', '4 round, super welterweight contest')
        text = text.replace('Katulusi 1-0.', 'Katulusi 1-0 who was making his pro debut.')
        bouts = read_sheet(DAY, URL, text.encode())['bouts']
        self.assertEqual(bouts[0]['weight_class'], 'Super Welterweight')
        self.assertNotIn('level', bouts[0])
        self.assertEqual(bouts[1]['level'], 'pro')
        self.assertNotIn('weight_class', bouts[1])

    def test_report_uses_fight_date_and_names_and_never_guesses_clocks(self):
        sheet = read_sheet(DAY, URL, POST.encode())
        self.assertTrue(sheet['complete'])
        self.assertEqual(sheet['promoter'], 'SOCA Fights')
        self.assertEqual((sheet['date'], sheet['city'], sheet['event']),
                         ('2026-12-10', 'Costa Mesa', 'Fight Club OC'))
        self.assertEqual([(b['winner'], b['sport'], b['method'], b['round']) for b in sheet['bouts']], [
            ('Sebastian Terteryan', 'boxing', 'KO', None),
            ('Mukater Katulusi', 'boxing', 'Decision', None),
            ('Nikolai Terteryan', 'boxing', 'KO', 2),
            ('Miguel Ceja', 'mma', 'Decision', None),
            ('Raymon Rivas', 'boxing', 'Draw', None),
            ('Jordan Fuentes', 'boxing', 'KO/TKO', 1),
        ])
        self.assertTrue(all(b['time'] == '' for b in sheet['bouts']))

    def test_exact_finish_clock_and_disputed_outcomes(self):
        text = POST.replace('Ceja took it to earn a decision.',
                            'Ceja submitted Velazquez at 1:28 of the second round.')
        bout = read_sheet(DAY, URL, text.encode())['bouts'][3]
        self.assertEqual((bout['round'], bout['time'], bout['method']), (2, '1:28', 'Submission'))
        self.assertIsNone(read_sheet(DAY, URL, text.replace('1:28', '1:65').encode()))
        conflict = text.replace('second round.', 'second round. Ceja won by decision.')
        self.assertIsNone(read_sheet(DAY, URL, conflict.encode()))

    def test_no_round_or_clock_from_an_earlier_exchange(self):
        for link in ('. ', ', but ', ' and then '):
            text = POST.replace('Fuentes finished him off in the first round.',
                                f'Araujo landed at 1:04 of the first round{link}Fuentes finished him off later.')
            with self.subTest(link=link):
                bout = read_sheet(DAY, URL, text.encode())['bouts'][-1]
                self.assertEqual((bout['round'], bout['time']), (None, ''))

    def test_count_out_requires_a_clear_attacker_and_victim(self):
        text = POST.replace('Terteryan dropped Chavez', 'Terteryan was dropped by Chavez')
        bout = read_sheet(DAY, URL, text.encode())['bouts'][2]
        self.assertEqual((bout['winner'], bout['loser'], bout['method'], bout['round']),
                         ('Brian Damian Chavez', 'Nikolai Terteryan', 'KO', 2))
        for unclear in ('Terteryan got dropped', 'Terteryan dropped his guard', 'Terteryan dropped Smith'):
            with self.subTest(unclear=unclear):
                text = POST.replace('Terteryan dropped Chavez', unclear)
                self.assertIsNone(read_sheet(DAY, URL, text.encode()))

    def test_verified_recap_can_revoke_a_cached_knockout(self):
        show = date(2026, 12, 10)
        index = f'<a class="post-card-link" href="{URL}"><time datetime="{DAY}"></time></a>'.encode()
        previous = [read_sheet(DAY, URL, POST.encode())]
        disputed = POST.replace('Terteryan dropped Chavez', 'Terteryan got dropped').encode()
        for content, expected in [(b'<html>Maintenance</html>', previous), (disputed, [])]:
            with patch('finish_feeds.fetch_document', side_effect=[index, content]):
                self.assertEqual(read_feed('soca', show, show, previous)['sheets'], expected)

    def test_stopping_an_advance_is_not_a_stoppage(self):
        for action in ('stopped Araujo’s advance', "stopped Araujo's jab", 'stopped Araujo from closing in'):
            with self.subTest(action=action):
                text = POST.replace('finished him off', action)
                self.assertIsNone(read_sheet(DAY, URL, text.encode()))

    def test_skip_incomplete_ambiguous_or_unrelated_posts(self):
        for old, new in [('six bouts', 'seven bouts'), ('December', 'February'), ('Costa Mesa', 'San Diego'),
                         ('Closing out the night', 'Next up'), ('MMA', 'kickboxing'),
                         ('Ceja took it to earn', 'Ceja wanted'), ('Araujo', 'Fuentes'),
                         ('a decision over Berry.', 'a decision over Berry. Berry won by decision.'),
                         ('<p>Moving into', '<p>Another fight is pending</p><p>Moving into')]:
            with self.subTest(old=old):
                self.assertIsNone(read_sheet(DAY, URL, POST.replace(old, new).encode()))
        self.assertIsNone(read_sheet('2026-12-12', URL, POST.encode()))
        self.assertIsNone(read_sheet(DAY, URL + 'unrelated/', POST.encode()))
        self.assertIsNone(read_sheet(DAY, URL, b''))
