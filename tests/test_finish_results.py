from unittest import TestCase
from unittest.mock import call, patch

from finish_results import read_results
from monday_finish import provisional_count


IDENTITY = '570c64b8-7fe2-4407-bda8-ff047747e001'
REGISTRY = f'https://combatreg.com/events/Local-Fights-2:{IDENTITY}'
CAMO = 'https://camomma.org/events/local-fights-2-example'
WIN = "Second Fighter defeated First Fighter by Submission (D'arce Choke) at 01:12 of Round 2"
HEADER = f'''<title>Local Fights 2 MMA Event Results</title>
<link rel="canonical" href="{REGISTRY}">
<table><tr><th>Name:</th><td>Local Fights 2</td></tr>
<tr><th>Date/Time:</th><td>December 12, 2026 7:00 PM +00:00</td></tr>
<tr><th>Location:</th><td>Local Arena, Sacramento, California United States</td></tr></table>'''
CAMO_HEADER = '''<div><span data-slot="badge">completed</span><span data-slot="badge">amateur</span>
    <h1>Local Fights 2</h1></div><p>When</p><p>Saturday, December 12, 2026</p>
    <h2>Bout Card</h2>'''
CAMO_BOUT = '''<div data-slot="card">
    <a href="/fighters/aa"><p title="Red Corner">First Fighter</p></a>
    <div><p>Bout 1</p><p>185 lbs · 3 × 2:00</p><p>TKO</p><p>R2 · 1:44</p></div>
    <a href="/fighters/bb"><span> Winner</span><p title="Blue Corner">Second Fighter</p></a></div>'''


def registry_row(text):
    return f'''<div class="event--basic-fight">
    <a href="/fighters/a">First Fighter</a><a href="/fighters/b">Second Fighter</a>
    <div class="col-sm-10">{text}</div></div>'''


class FinishResultsTests(TestCase):
    card = dict(name='Local Fights 2', date='2026-12-12', state='ca', category='mma', venue='Local Arena')

    def sheet(self, html, url=REGISTRY, *, invalidated=None, **options):
        return read_results('local', dict(self.card, url=url, results_html={url: html}, **options),
                            invalidated=invalidated)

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
        self.assertIsNone(self.sheet(html, category='boxing'))

    def test_registry_mma_split_decision_counts_for_competitiveness(self):
        report = self.sheet(HEADER + registry_row(
            'Second Fighter defeated First Fighter by Decision (Split) at 05:00 of Round 3'))
        self.assertEqual(report['bouts'][0]['method'], 'Split Decision')

    def test_registry_boxing_sheet_with_round_only_decisions_and_stoppages(self):
        # Combat Registry uses these forms on DSP II and Monte Cristo Team, Dec 5.
        lines = [
            ('Decision (Split) of Round 4', 'Split Decision', 4, ''),
            ('Decision (Majority) of Round 8', 'Majority Decision', 8, ''),
            ('Decision (Unanimous) at 03:00 of Round 3', 'Unanimous Decision', 3, '03:00'),
            ('TKO of Round 1', 'TKO', 1, ''),
            ('KO at 02:35 of Round 1', 'KO', 1, '02:35'),
        ]
        rows = ''.join(registry_row(f'Second Fighter defeated First Fighter by {line}').replace('Fighter', f'Fighter {i}')
                       for i, (line, *_) in enumerate(lines))
        for label in ('BOX', 'Boxing'):
            html = HEADER.replace('MMA Event', label + ' Event') + rows
            report = self.sheet(html, category='boxing', sport_label='Boxing')
            self.assertTrue(report['complete'])
            self.assertEqual([(b['sport'], b['method'], b['round'], b['time']) for b in report['bouts']],
                             [('boxing', method, number, clock) for _, method, number, clock in lines])
            self.assertFalse(self.sheet(html + registry_row('TBD'), category='boxing')['complete'])
            self.assertIsNone(self.sheet(html))

    def test_registry_boxing_rejects_ambiguous_sports_clocks_and_methods(self):
        header = HEADER.replace('MMA Event', 'BOX Event')
        for method in ('Submission of Round 2', 'TKO at 03:01 of Round 1', 'TKO at of Round 1', 'Decision'):
            row = registry_row('Second Fighter defeated First Fighter by ' + method)
            self.assertIsNone(self.sheet(header + row, category='boxing'))
        row = registry_row('Second Fighter defeated First Fighter by TKO of Round 1')
        self.assertIsNone(self.sheet(HEADER + row))
        self.assertIsNone(self.sheet(header.replace('BOX Event', 'HYB Event') + row, category='boxing'))
        for title in ('Thai Championship Boxing 54', 'BKFC 97', 'Bareknuckle Championship'):
            self.assertIsNone(self.sheet(header.replace('Local Fights 2', title) + row, category='boxing', name=title))

    def test_registry_allows_only_quoted_middle_nickname_variations(self):
        html = HEADER + registry_row(WIN.replace('First Fighter', 'Chevvy Bridges'))
        for name in ('Chevvy "The Wildman" Bridges', 'Chevvy  “The Wildman” Bridges'):
            report = self.sheet(html.replace('First Fighter', name))
            self.assertTrue(report['complete'])
            self.assertEqual(report['bouts'][0]['loser'], 'Chevvy Bridges')
        for name in ('Chevvy The Wildman Bridges', 'Chevvy "The Wildman" Smith', 'Chevvy "Bridges"'):
            self.assertIsNone(self.sheet(html.replace('First Fighter', name)))

    def test_registry_metadata_follows_named_results_not_fighter_order(self):
        first = '/fighters/First-Fighter:B88FE9A38A72228F'
        second = '/fighters/Second-Fighter:B7FF949597FEC0AD'
        sidebar = f'''<aside class="event--sidebar">
            <a href="/events/results/promotion/local:{IDENTITY}">Local Promotions</a></aside>'''
        fields = '''<div class="row"><div class="event--title-column">Record:</div>
            <div class="col-sm-5">8-2-0</div><div class="col-sm-5">3-2-0</div></div>
            <div class="row"><div class="event--title-column">Weight:</div>
            <div class="col-sm-5">Lightweight</div><div class="col-sm-5">Lightweight</div></div>'''
        row = registry_row(WIN).replace('/fighters/a', first).replace('/fighters/b', second)
        row = row.replace('>Second Fighter</a>', '>Second "Fast" Fighter</a>')
        html = HEADER + row.replace('<div class="col-sm-10">', fields + '<div class="col-sm-10">') + sidebar
        report = self.sheet(html)
        self.assertEqual(report['promoter'], 'Local Promotions')
        bout, = report['bouts']
        self.assertEqual((bout['winner_path'], bout['loser_path']), (second, first))
        self.assertEqual((bout['winner_id'], bout['loser_id']),
                         ('registry:b7ff949597fec0ad', 'registry:b88fe9a38a72228f'))
        self.assertEqual(bout['weight_class'], 'Lightweight')
        self.assertFalse({'level', 'winner_record', 'loser_record', 'scores'} & bout.keys())
        logo = html.replace('Local Promotions</a>', '<img title="Local Promotions"/></a>')
        self.assertEqual(self.sheet(logo)['promoter'], 'Local Promotions')
        self.assertEqual(self.sheet(html, sport_label='Professional MMA')['bouts'][0]['level'], 'pro')
        self.assertEqual(self.sheet(html, sport_label='Amateur MMA')['bouts'][0]['level'], 'amateur')
        self.assertNotIn('level', self.sheet(html, sport_label='Pro-am MMA')['bouts'][0])
        self.assertNotIn('weight_class', self.sheet(html.replace('Lightweight', 'Featherweight', 1))['bouts'][0])
        for wrong in (first, second + '?ref=other', '/fighters/Second:deadbeef', '/fighters/../' + second):
            changed = self.sheet(html.replace(second, wrong))['bouts'][0]
            self.assertNotIn('winner_id', changed)
            self.assertNotIn('winner_path', changed)

    def test_explicit_bare_knuckle_evidence_overrides_registry_mma_label(self):
        title = 'Gamebred FC Miami Mayhem The Semi-Finals'
        html = HEADER + registry_row(WIN)
        self.assertIsNone(self.sheet(html.replace('Local Fights 2', title), name=title))
        self.assertIsNone(self.sheet(html, sport_label='Pro Bareknuckle MMA'))
        self.assertIsNone(self.sheet(html, promoter='Gamebred FC'))
        self.assertIsNone(self.sheet(html.replace('class="event--basic-fight">',
                                                  'class="event--basic-fight">Bare Knuckle MMA ')))
        self.assertTrue(self.sheet(html, sport_label='MMA & other combat sports')['complete'])

    def test_only_matching_live_sheet_can_invalidate_a_previous_report(self):
        invalidated = set()
        partial = HEADER + registry_row('TBD')
        for html in ('', HEADER, HEADER + registry_row(WIN), partial.replace('12, 2026', '11, 2026'),
                     partial.replace(IDENTITY, IDENTITY[:-1] + '3')):
            self.sheet(html, invalidated=invalidated)
        self.assertEqual(invalidated, set())
        self.assertIsNone(self.sheet(partial, invalidated=invalidated))
        self.assertEqual(invalidated, {REGISTRY})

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
        invalidated = set()
        report = read_results('local', card, invalidated=invalidated)
        self.assertEqual(invalidated, set())
        self.assertFalse(report['complete'])
        self.assertEqual(report['bouts'][0]['winner'], 'Second Fighter')
        edited = dict(recap, body='Second Fighter won.', result_lines=[WIN])
        self.assertEqual(read_results('local', dict(card, recap=edited))['bouts'], report['bouts'])
        self.assertIsNone(read_results('local', dict(card, date='2026-11-01')))
        self.assertIsNone(self.sheet(HEADER + registry_row('TBD'), recap=recap))

    def test_camo_requires_exact_completed_card_and_explicit_winner(self):
        html = CAMO_HEADER + CAMO_BOUT
        report = self.sheet(html, CAMO)
        self.assertTrue(report['complete'])
        self.assertEqual(report['bouts'], [
            dict(winner='Second Fighter', loser='First Fighter', method='TKO', round=2, time='1:44',
                 level='amateur', weight_class='185 lbs')])
        for wrong in (html.replace('Winner', 'Draw'), html.replace('TKO', 'VS'), html.replace('completed', 'pending'),
                      html.replace('First Fighter', 'TBD'), html.replace('12, 2026', '13, 2026')):
            self.assertIsNone(self.sheet(wrong, CAMO))
        self.assertFalse(self.sheet(html.replace('amateur', 'pro_am'), CAMO)['complete'])

    def test_unfinalized_amateur_card_preserves_denominator_and_only_verified_outcomes(self):
        header = CAMO_HEADER.replace('<span data-slot="badge">completed</span>', '')
        rows = []
        for number in range(1, 16):
            row = CAMO_BOUT.replace('Bout 1', f'Bout {number}').replace('First Fighter', f'First Fighter {number}')
            row = row.replace('Second Fighter', f'Second Fighter {number}')
            if number == 4:
                row = row.replace('<span> Winner</span>', '').replace('<p>TKO</p><p>R2 · 1:44</p>', '<p>VS</p>')
            rows.append(row)
        sheet = self.sheet(header + ''.join(rows), CAMO)
        self.assertFalse(sheet['complete'])
        self.assertEqual((provisional_count(sheet), sheet['listed_count']), (14, 15))
        self.assertNotIn('First Fighter 4', [b['loser'] for b in sheet['bouts']])
        self.assertFalse(provisional_count(self.sheet(header + ''.join(rows[1:]), CAMO)))
        self.assertIsNone(self.sheet(CAMO_HEADER.replace('completed', 'pending') + ''.join(rows), CAMO))
        all_verified = header + ''.join(rows[:3])
        self.assertEqual(provisional_count(self.sheet(all_verified, CAMO)), 3)
        self.assertTrue(self.sheet(CAMO_HEADER + ''.join(rows[:3]), CAMO)['complete'])

    def test_registry_half_verified_mma_rows_qualify_without_boxing_or_recap_credit(self):
        def row(i, result):
            return registry_row(result).replace('First Fighter', f'First Fighter {i}').replace(
                'Second Fighter', f'Second Fighter {i}')
        html = HEADER + ''.join(row(i, WIN if i < 3 else 'TBD') for i in range(6))
        sheet = self.sheet(html)
        self.assertEqual((provisional_count(sheet), sheet['listed_count']), (3, 6))
        self.assertFalse(provisional_count(self.sheet(html + row(6, 'TBD'))))
        boxing = html.replace('MMA Event', 'BOX Event').replace("Submission (D'arce Choke)", "TKO")
        self.assertFalse(provisional_count(self.sheet(boxing, category='boxing')))
        self.assertIsNone(self.sheet(html + row(0, WIN)))
        self.assertFalse(provisional_count(self.sheet(html.replace('01:12', '09:90', 1))))

    def test_camo_verified_profiles_promoter_and_no_post_fight_records(self):
        red = 'da1bdaee-a5ff-4b59-93d0-4d804f1d95c3'
        blue = '3a186e45-9378-4081-ac5e-5fe3bb34eadb'
        promoter = f'<span>Promoted by<!-- --> <a href="/promoters/{IDENTITY}">Local Promoter</a></span>'
        html = CAMO_HEADER.replace('</h1>', '</h1>' + promoter) + CAMO_BOUT
        html = html.replace('/fighters/aa', '/fighters/' + red).replace('/fighters/bb', '/fighters/' + blue)
        html = html.replace('Second Fighter</p>', 'Second Fighter</p><p>Oakland · 3–1–0</p>')
        report = self.sheet(html, CAMO)
        self.assertEqual(report['promoter'], 'Local Promoter')
        bout, = report['bouts']
        self.assertEqual((bout['winner_id'], bout['loser_id']), ('camo:' + blue, 'camo:' + red))
        self.assertFalse({'winner_record', 'loser_record', 'scores'} & bout.keys())
        self.assertNotIn('level', self.sheet(html.replace('amateur', 'pro_am'), CAMO)['bouts'][0])
        self.assertNotIn('winner_id', self.sheet(html.replace(blue, 'invalid'), CAMO)['bouts'][0])
        self.assertNotIn('promoter', self.sheet(html.replace('Promoted by', 'Presented by'), CAMO))

    def test_registry_id_check_does_not_block_a_verified_camo_alternate(self):
        other = REGISTRY.replace(IDENTITY, IDENTITY[:-1] + '2')
        card = dict(self.card, url=REGISTRY, lineup_sources=[('Other registry ID', other), ('CAMO', CAMO)])
        html = CAMO_HEADER + CAMO_BOUT
        with patch('finish_results.fetch_html', side_effect=[OSError(), html]) as fetch:
            report = read_results('registry-' + IDENTITY, card)
        self.assertEqual(fetch.call_args_list, [call(REGISTRY), call(CAMO)])
        self.assertTrue(report['complete'])
        self.assertEqual((report['url'], report['source']), (CAMO, 'CAMO'))
        for wrong in (html.replace('Local Fights 2', 'Local Fights 3'), html.replace('12, 2026', '13, 2026'),
                      html.replace('completed', 'pending'), f'<link rel="canonical" href="{CAMO}-wrong">' + html):
            with patch('finish_results.fetch_html', side_effect=[OSError(), wrong]):
                self.assertIsNone(read_results('registry-' + IDENTITY, card))

    def test_camo_missing_bout_number_invalidates_a_previous_report(self):
        later = CAMO_BOUT.replace('First Fighter', 'Third Fighter').replace('Second Fighter', 'Fourth Fighter')
        invalidated = set()
        for number in ('2', '3'):
            html = CAMO_HEADER + CAMO_BOUT + later.replace('Bout 1', 'Bout ' + number)
            report = self.sheet(html, CAMO, invalidated=invalidated)
            self.assertEqual(report['complete'], number == '2')
            self.assertEqual(invalidated, set() if number == '2' else {CAMO})

    def test_verified_camo_alias_supplies_its_own_title_and_url_only_on_the_same_date(self):
        uid = 'af077c66-ec78-4459-92ba-0da34e128ab5'
        registry = 'https://combatreg.com/events/SSP71:' + uid
        camo = 'https://camomma.org/events/ssp-mma-l1919'
        card = dict(self.card, name='SSP71', url=registry)
        html = CAMO_HEADER.replace('Local Fights 2', 'SSP MMA') + CAMO_BOUT
        with patch('finish_results.fetch_html', side_effect=[TimeoutError(), html]) as fetch:
            report = read_results('registry-' + uid, card)
            self.assertEqual(fetch.call_args_list, [call(registry), call(camo)])
            self.assertEqual(report['url'], camo)
        with patch('finish_results.fetch_html', side_effect=TimeoutError) as fetch:
            self.assertIsNone(read_results('registry-' + uid, dict(card, date='2026-12-13')))
            fetch.assert_called_once_with(registry)
        with patch('finish_results.fetch_html', side_effect=[TimeoutError(), html.replace('SSP MMA', 'Other MMA')]):
            self.assertIsNone(read_results('registry-' + uid, card))

    def test_camo_checks_round_and_clock_against_scheduled_limits(self):
        html = CAMO_HEADER + CAMO_BOUT
        for stamp in ('R4 · 0:01', 'R1 · 2:01', 'R7 · 9:00'):
            self.assertIsNone(self.sheet(html.replace('R2 · 1:44', stamp), CAMO))
        for stamp, time in [('R3 · 2:00', '2:00'), ('R1 · 0:00', ''), ('R1 · 00:00', ''), ('R2 · 0:00', '0:00')]:
            report = self.sheet(html.replace('R2 · 1:44', stamp), CAMO)
            self.assertEqual(report['bouts'][0]['time'], time)
