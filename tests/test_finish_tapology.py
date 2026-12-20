from datetime import date
from unittest import TestCase
from unittest.mock import Mock

from finish_tapology import lookup_tapology


URL = 'https://www.tapology.com/fightcenter/fighters/135-taylor-green'
NAME = 'Taylor Green'
DAY = '2026-12-10'


def profile(body, record=''):
    return f'''<title>Taylor Green ("Speedy") | MMA Fighter Page | Tapology</title>
        <link rel="canonical" href="{URL}">{record}
        <div id="fighterRecord"><section class="fighterFightResults">{body}</section></div>'''


def bout(bid=123, day='2025 Mar 8', status='win', marker='W', sport='mma'):
    return f'''<div class="fighter-record-bout" id="b{bid}" data-bout-id="{bid}"
        data-sport="{sport}" data-status="{status}">
        <div class="record-result-rail">{marker} DEC</div>
        <a href="/fightcenter/fighters/246-kelly-james">Kelly James</a>
        <span title="Fighter Record Before Fight">7-1</span>
        <span title="Opponent Record Before Fight">3-2</span>
        <a href="/fightcenter/bouts/{bid}-fight-night">Decision</a>
        <a href="/fightcenter/events/456-fight-night">{day}</a>
        <div class="details">Weight: Lightweight · 155 lbs · Weigh-In: 154.5 lbs</div>
        <div class="displayLocation"><img src="/assets/flags/US-123.gif">
        <span>Fresno, California</span><span>Stadium</span></div></div>'''


def group(rows, label='professional'):
    return f'<header>{label} bouts</header><div>{rows}</div>'


def lookup(content, *, url=URL, name=NAME, sport='mma', level='pro', before=DAY):
    return lookup_tapology(url, name, sport, level, before, lambda _: content.encode())


class TapologyHistoryTests(TestCase):
    def test_rejects_invalid_inputs_before_fetch(self):
        get = Mock()
        for url in (None, URL + '/..', URL + '#b7', URL + '?event=1', URL + '%2F..',
                    URL.replace('https:', 'http:'), URL.replace('.com/', '.com.evil.test/'),
                    URL.replace('.com/', '.com@localhost/'), URL.replace('fighters', 'events')):
            with self.subTest(url=url):
                self.assertIsNone(lookup_tapology(url, NAME, 'mma', 'pro', DAY, get))
        self.assertIsNone(lookup_tapology(URL, NAME, 'mma', 'pro', 'bad day', get))
        get.assert_not_called()

    def test_requires_canonical_profile_and_exact_public_name(self):
        page = profile(group(bout()))
        self.assertIsNone(lookup(page, name='Tay Green'))
        self.assertIsNone(lookup(page.replace(URL, URL + '-other')))
        self.assertIsNone(lookup(page + f'<link rel="canonical" href="{URL}-other">'))
        self.assertIsNone(lookup('<title>Busy</title>'))
        self.assertIsNone(lookup_tapology(URL, NAME, 'mma', 'pro', DAY, Mock(side_effect=TimeoutError())))

    def test_filters_by_sport_level_and_exclusive_cutoff(self):
        page = profile(group(bout(1, '2026 Dec 10') + bout(2, '2026 Dec 12')
                             + bout(3, sport='boxing') + bout())
                       + group(bout(4), 'amateur'))
        self.assertEqual(lookup(page, before=date(2026, 12, 10)), [{
            'date': '2025-03-08', 'opponent': 'Kelly James', 'opponent_id': 'tapology:246',
            'opponent_record': '3-2-0', 'result': 'W', 'sport': 'mma', 'level': 'pro',
            'state': 'ca', 'weight_class': 'Lightweight',
            'url': 'https://www.tapology.com/fightcenter/bouts/123-fight-night',
        }])
        self.assertEqual(len(lookup(page, level='amateur')), 1)
        self.assertEqual(len(lookup(page, sport='boxing')), 1)

    def test_ambiguous_or_unfinished_rows_do_not_count(self):
        for row in (bout(status='cancelled'), bout(status='no contest'), bout(marker='L'),
                    bout(day='2025 Feb 29'), bout(day='2024 May'),
                    bout().replace('Decision', 'Exhibition Boxing'),
                    bout().replace('Kelly James', 'K. James'), bout().replace('246-', '135-')):
            self.assertEqual(lookup(profile(group(row))), [])
        self.assertIsNone(lookup(profile(group(bout() + bout(status='loss', marker='L')))))
        self.assertEqual(len(lookup(profile(group(bout() + bout())))), 1)

    def test_single_group_has_to_match_explicit_record(self):
        row = bout(sport='boxing').replace('Lightweight · 155 lbs', '135 lbs')
        record = '<div><strong>Pro Boxing Record:</strong>3-1-0 (Win-Loss-Draw)</div>'
        page = profile(row, record)
        self.assertEqual(lookup(page, sport='boxing')[0]['weight_class'], '135 lbs')
        self.assertIsNone(lookup(page, sport='boxing', level='amateur'))
        self.assertIsNone(lookup(page.replace('3-1-0', '0-0-0'), sport='boxing'))
        self.assertIsNone(lookup(profile(row), sport='boxing'))

    def test_legacy_profile_fragment_and_no_guessed_metadata(self):
        row = bout(status='draw', marker='D').replace('href="/fightcenter/events/456-fight-night"',
                                                      'href="javascript:void(0)"')
        row = row.replace('href="/fightcenter/bouts/123-fight-night"', 'title="Promotion Page"')
        row = row.replace('US-123', 'MX-123').replace('Weight: Lightweight · 155 lbs · ', '')
        item, = lookup(profile(group(row.replace('3-2', 'N/A'))))
        self.assertEqual((item['url'], item['result']), (URL + '#b123', 'D'))
        self.assertFalse({'state', 'weight_class', 'opponent_record'}.intersection(item))
