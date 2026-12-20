from unittest import TestCase
from unittest.mock import Mock

from finish_profiles import lookup_classified, lookup_record, profile_url


DAY = '2026-12-12'
NAME = 'First Fighter'
CAMO = 'camo:12345678-1234-4567-89ab-0123456789ab'
REGISTRY = 'registry:1234567890abcdef'
PATH = '/fighters/First-Fighter:1234567890ABCDEF'


def profile(url):
    return f'<link rel="canonical" href="{url}"><h1>{NAME}</h1>'


def row(day, status, prior):
    return f'''<tr><td>OFF</td><td>{day}</td><td><span class="{status}">{status[0]}</span> ({prior})</td>
    <td><a href="/fighters/Second-Fighter:1234567890AAAAAA">Second Fighter</a></td><td></td>
    <td>Decision<br><a href="/events/Show:00000000-1111-2222-3333-444444444444">Show</a></td>
    <td>3</td><td>3:00</td><td></td></tr>'''


def table(discipline, rows):
    return f'''<h4 class="section-header">Official {discipline} Fight Record</h4>
    <div class="mma-record"><table class="fighter-record"><tbody>{rows}</tbody></table></div>'''


def camo_row(stamp, result):
    return f'''<div><span title="{result}"><span>{result[0]}</span> <span>{result}</span></span>
    <a href="/fighters/11111111-2222-3333-4444-555555555555">Other Fighter</a>
    <p>Show <span>· <!-- -->{stamp}</span></p><p>Decision · R3 · 3:00</p></div>'''


REG = profile('https://combatreg.com' + PATH)
PRIOR = row('01/10/2026', 'Win', '0-0-0') + row('03/12/2026', 'Draw', '1-0-0')
TODAY = row('12/12/2026', 'Loss', '1-0-1')
CAM = (profile('https://camomma.org/fighters/' + CAMO[5:]) +
       '<meta name="description" content="First Fighter — licensed CAMO amateur MMA fighter profile">' +
       ''.join(f'<div data-slot="card-content">1 {label}</div>' for label in ('Wins', 'Losses', 'Draws')) +
       '<div data-slot="card"><div data-slot="card-title">Bout History <span>3</span></div>' +
       camo_row('12/14/26', 'Loss') + camo_row('12/12/26', 'Draw') +
       '<template id="P:3"></template></div><div hidden id="S:2">' + camo_row('8/7/26', 'Win') +
       '</div><script>$RS("S:2","P:3")</script>')


class FinishProfileTests(TestCase):
    def registry(self, content, sport='mma', level='pro'):
        return lookup_record(REGISTRY, NAME, sport, level, DAY, lambda _: content.encode(), path=PATH)

    def camo(self, content):
        return lookup_record(CAMO, NAME, 'mma', 'amateur', DAY, lambda _: content.encode())

    def test_exact_identity_only_and_single_get(self):
        get = Mock(return_value=CAM.encode())
        for ident, path, sport, level in (
                (CAMO, None, 'mma', 'pro'), (CAMO, None, 'boxing', 'amateur'),
                (REGISTRY, PATH, 'mma', 'unknown'), (REGISTRY, None, 'mma', 'pro'),
                (REGISTRY, PATH[:-1] + 'A', 'mma', 'pro'), (REGISTRY, PATH + '?next=x', 'mma', 'pro'),
                (REGISTRY, 'https://example.org' + PATH, 'mma', 'pro'), (CAMO + '/x', None, 'mma', 'amateur')):
            self.assertIsNone(lookup_record(ident, NAME, sport, level, DAY, get, path))
        get.assert_not_called()
        self.assertEqual(lookup_record(CAMO, NAME, 'mma', 'amateur', DAY, get), '1-0-0')
        get.assert_called_once_with(profile_url(CAMO))
        self.assertIsNone(self.camo(CAM.replace('First Fighter', 'Other Fighter')))
        self.assertIsNone(self.camo(CAM.replace(CAMO[5:], 'other-id')))

    def test_camo_streamed_rows_same_day_and_future_excluded(self):
        self.assertEqual(self.camo(CAM), '1-0-0')
        for before, after in [('Bout History', 'Different table'), ('<span>3', '<span>2'),
                              ('1 Wins', '2 Wins'), ('8/7/26', 'invalid'), ('$RS', '$Missing'),
                              ('amateur MMA', 'amateur boxing'), ('title="Win"', 'title="Loss"')]:
            with self.subTest(before=before):
                self.assertIsNone(self.camo(CAM.replace(before, after)))

    def test_registry_separates_disciplines_and_levels(self):
        html = (REG + table('Professional Kickboxing', TODAY) +
                table('Amateur MMA', row('12/12/2026', 'Win', '0-0-0')) +
                table('Professional MMA', TODAY + PRIOR) +
                table('Professional Boxing', PRIOR + TODAY))
        self.assertEqual(self.registry(html), '1-0-1')
        self.assertEqual(self.registry(html, 'mma', 'amateur'), '0-0-0')
        self.assertEqual(self.registry(html, 'boxing'), '1-0-1')
        self.assertIsNone(self.registry(html, 'boxing', 'amateur'))

    def test_registry_missing_history_or_disputed_identity(self):
        html = REG + table('Professional MMA', PRIOR + TODAY)
        for before, after in [('0-0-0', '2-1-0'), ('1-0-1', '1-0-0'), ('OFF', 'NRB'),
                              ('class="Win"', 'class="Loss"'), ('01/10/2026', '03/12/2026'),
                              ('>Show<', '>BKFC 5<'), ('>Show<', '>Show *<'), (NAME, 'Another Fighter')]:
            with self.subTest(before=before):
                self.assertIsNone(self.registry(html.replace(before, after)))
        self.assertIsNone(self.registry(html + table('Professional MMA', PRIOR)))

    def test_registry_without_target_row_requires_mma_total(self):
        stats = '<table class="fighter-info"><tr><th>Pro Record</th><td>1-0-1 (Win-Loss-Draw)</td></tr></table>'
        self.assertEqual(self.registry(REG + stats + table('Professional MMA', PRIOR)), '1-0-1')
        self.assertIsNone(self.registry(REG + stats + table('Professional Boxing', PRIOR), 'boxing'))
        self.assertIsNone(self.registry(REG + stats.replace('1-0-1', '2-0-1') + table('Professional MMA', PRIOR)))
        self.assertIsNone(lookup_record(REGISTRY, NAME, 'mma', 'pro', DAY, Mock(side_effect=TimeoutError), PATH))

    def test_registry_level_from_unique_event_day_single_request(self):
        get = Mock(return_value=(REG + table('Professional MMA', TODAY + PRIOR)
                                 + table('Amateur MMA', PRIOR)).encode())
        self.assertEqual(lookup_classified(REGISTRY, NAME, 'mma', DAY, get, PATH), ('pro', '1-0-1'))
        get.assert_called_once_with('https://combatreg.com' + PATH)
        get.return_value = (REG + table('Amateur Boxing', TODAY)).encode()
        self.assertEqual(lookup_classified(REGISTRY, NAME, 'boxing', DAY, get, PATH), ('amateur', None))

    def test_registry_classification_rejects_ambiguous_or_unsupported_result(self):
        main = table('Professional MMA', TODAY + PRIOR)
        for content in (main + table('Amateur MMA', TODAY), main + table('Amateur Kickboxing', TODAY),
                        main.replace('MMA', 'Boxing'), main.replace('Professional ', ''), main.replace(TODAY, ''),
                        main.replace('OFF', 'NRB'), main.replace('>Show<', '>BKFC 100<')):
            self.assertIsNone(lookup_classified(REGISTRY, NAME, 'mma', DAY,
                                                Mock(return_value=(REG + content).encode()), PATH))
        get = Mock()
        self.assertIsNone(lookup_classified(CAMO, NAME, 'mma', DAY, get))
        get.assert_not_called()
