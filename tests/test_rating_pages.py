import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from bs4 import BeautifulSoup

from app import create_app
from rating_pages import PAGE_SIZE, register_rating_pages


WEEKS = ['2026-12-20', '2026-12-13']
BASE = '/regional/rankings'


def fighter(name, **fields):
    row = dict(name=name, sport='mma', level='pro', division='Lightweight', rating=1542.3,
               confidence='Medium', schedule=1518.9, last_state='tx', linked_states=['tx', 'ca'],
               history=[], history_count=0, history_url='',
               wins=3, losses=1, draws=0, total=4, first_seen='2026-12-09', last_seen=WEEKS[1],
               provisional=False, rank=8, change=0, source_url='https://combatreg.com/events/show')
    return dict(row, **fields)


class RankingPageTests(TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, {'REGIONAL_RANKINGS_PUBLIC': '1'}))
        folder = Path(self.enterContext(TemporaryDirectory()))
        app = create_app(folder/'test.db', discussion_database_url='')
        app.testing = True
        if 'regional_rankings' not in app.view_functions:
            register_rating_pages(app)
        self.store = app.extensions['nationwide'] = object()
        self.client = app.test_client()
        self.entries = [fighter('Álex Ramírez', change=12.4), fighter('Dee Smith', sport='boxing',
                        level='amateur', rank=3, change=-3.2, division='Featherweight'),
                        fighter('New Name', level='unknown', first_seen='2026-12-14',
                                last_seen=WEEKS[0], source_url='javascript:alert(0)')]
        self.promoters = [dict(name='Capitol Fights', total=27, cards=3, score=72.3, first_seen='2026-12-06',
                               alumni=12, ranked_alumni=2, confidence='Low',
                               last_seen=WEEKS[1], provisional=False, rank=4, change=1.5, source_url='')]

        def snapshot(store, week=None):
            self.assertIs(store, self.store)
            if week and week not in WEEKS:
                return None, WEEKS
            return dict(end=week or WEEKS[0], fighters=self.entries, promoters=self.promoters,
                        has_issue=week != WEEKS[1]), WEEKS
        self.backend = self.enterContext(patch('rating_pages.public_snapshot', side_effect=snapshot))

    def page(self, url=BASE):
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        return BeautifulSoup(response.data, 'html.parser').select_one('#ratings')

    def test_hidden_by_default_before_any_lookup_or_redirect(self):
        os.environ.pop('REGIONAL_RANKINGS_PUBLIC')
        for path in ('', '?view=promoters', '?week=2026-12-13&view=promoters',
                     '/2026-12-13', '/2026-12-13?level=pro&q=alex', '/2026-12-13?view=promoters'):
            with self.subTest(path=path):
                response = self.client.get(BASE + path)
                self.assertEqual(response.status_code, 404)
                self.assertIsNone(response.location)
        for method in ('HEAD', 'OPTIONS', 'POST'):
            self.assertEqual(self.client.open(BASE, method=method).status_code, 404)
        self.backend.assert_not_called()

    def test_only_explicit_opt_in_exposes_the_archive(self):
        for value in ('0', 'true', '', 'yes'):
            os.environ['REGIONAL_RANKINGS_PUBLIC'] = value
            self.assertEqual(self.client.get(BASE + '/2026-12-13?view=promoters').status_code, 404)
        self.backend.assert_not_called()
        os.environ['REGIONAL_RANKINGS_PUBLIC'] = '1'
        self.assertIn('Capitol Fights', self.page(BASE + '/2026-12-13?view=promoters').get_text())
        self.backend.assert_called_once_with(self.store, '2026-12-13')

    def test_filters_do_not_renumber_and_search_handles_accents(self):
        page = self.page(BASE + '?sport=mma&level=pro&q=alex+ramirez')
        self.assertEqual(page.select_one('tbody th strong').text, 'Álex Ramírez')
        self.assertEqual(page.select_one('tbody .rr-rank').text, '8')
        self.assertIn('+12.4', page.get_text())
        self.assertIn('Lightweight', page.get_text())
        self.assertTrue(page.select_one('a[href="https://combatreg.com/events/show"]'))
        self.assertTrue(page.select_one('a[href="/regional/monday-finish/2026-12-20"]'))
        self.assertNotIn('Dee Smith', page.get_text())
        self.assertIn('No matches', self.page(BASE + '?q=missing').get_text())

    def test_unknown_level_and_newcomers_do_not_gain_rank_from_filter(self):
        page = self.page(BASE + '?status=new')
        self.assertEqual([r.text for r in page.select('tbody strong')], ['New Name'])
        self.assertEqual(page.select_one('tbody .rr-rank').text, '—')
        self.assertIn('Provisional', page.get_text())
        self.assertFalse(page.select('a[href^="javascript:"]'))
        ranked = self.page(BASE + '?status=ranked')
        self.assertNotIn('New Name', ranked.get_text())
        self.assertIn('-3.2', ranked.get_text())

    def test_week_picker_and_promoter_view(self):
        r = self.client.get(BASE + '?week=2026-12-13&view=promoters&sport=boxing')
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r.location, BASE + '/2026-12-13?view=promoters')
        page = self.page(r.location)
        self.assertIn('Capitol Fights', page.get_text())
        self.assertIn('3 cards · 27 fights', page.get_text())
        self.assertIn('72.3', page.get_text())
        self.assertIn('2 of 12 alumni', page.get_text())
        self.assertIn('Low confidence', page.get_text())
        self.assertFalse(page.select('select[name="sport"],select[name="level"],select[name="division"]'))
        self.assertFalse(page.select('a[href*="monday-finish/2026-12-13"]'))
        self.assertEqual(page.select_one('option[selected]')['value'], WEEKS[1])
        self.promoters[0].update(cards=2)
        self.assertIn('Provisional', self.page(r.location).get_text())

    def test_pagination_preserves_snapshot_and_current_filters(self):
        self.entries[:] = [fighter(f'Boxer {i:03}', sport='boxing', rank=i) for i in range(1, PAGE_SIZE + 2)]
        first = self.page(BASE + '?q=Boxer&sport=boxing&level=pro&status=ranked&division=Lightweight&state=tx&page=-4')
        self.assertEqual(len(first.select('.rr-data')), PAGE_SIZE)
        link = first.select_one('a[rel=next]')['href']
        for part in (WEEKS[0], 'q=Boxer', 'sport=boxing', 'level=pro', 'status=ranked', 'division=Lightweight', 'state=tx'):
            self.assertIn(part, link)
        second = self.page(link)
        self.assertEqual(len(second.select('.rr-data')), 1)
        self.assertEqual(second.select_one('tbody .rr-rank').text, str(PAGE_SIZE + 1))
        self.assertTrue(second.select_one('a[rel=prev]'))

    def test_class_filter_requires_confirmed_division_and_three_tracked_results(self):
        self.entries.extend([fighter('Missing Class', division='', weight_class='155', rank=1),
                             fighter('Short Record', total=2, wins=2, losses=0, rank=1),
                             fighter('Different Class', division='Flyweight', rank=1)])
        page = self.page(BASE + '?division=lightweight&status=ranked')
        self.assertEqual([r.text for r in page.select('tbody strong')], ['Álex Ramírez'])
        self.assertEqual(page.select_one('select[name=division] option[selected]').text, 'Lightweight')
        self.assertEqual(page.select_one('tbody .rr-rank').text, '8')
        self.assertIn('Medium confidence', page.get_text())
        unknown = self.page(BASE + '?division=unknown')
        self.assertEqual([r.text for r in unknown.select('tbody strong')], ['Missing Class'])
        self.assertEqual(unknown.select_one('tbody .rr-rank').text, '—')
        self.assertNotIn('Elo', unknown.get_text())

    def test_verified_earlier_results_are_included_once_and_sources_are_safe(self):
        self.entries[:] = [fighter('Example Fighter', total=3, wins=2, losses=1, history_count=2,
            history_url='https://combatreg.com/fighters/test', history=[
                dict(date='2025-02-11', result='L', opponent='First Opponent', state='tx', url='javascript:alert(1)'),
                dict(date='2025-07-19', result='W', opponent='Second Opponent', url='https://example.org/archive'),
                dict(date='2026-12-13', result='W', opponent='Third Opponent', state='ca', url='https://example.org/latest'),
                dict(date='2026-12-23', result='D', opponent='Future Opponent', url='https://example.org/future')])]
        page = self.page(BASE + '?status=ranked')
        self.assertIn('2–1–0', page.select_one('.rr-record span').parent.get_text())
        self.assertIn('Includes 2 earlier results', page.select_one('summary').get_text())
        self.assertEqual([r.text for r in page.select('.rr-evidence li b')], ['W','W','L'])
        self.assertIn('CA · TX', page.get_text())
        self.assertNotIn('Future Opponent', page.get_text())
        self.assertTrue(page.select_one('a[href="https://combatreg.com/fighters/test"]'))
        self.assertTrue(page.select_one('a[href="https://example.org/archive"]'))
        self.assertFalse(page.select('a[href^="javascript:"]'))

    def test_division_context_is_independent_of_state_search_and_confidence(self):
        self.entries.extend([fighter('Alex North', confidence='High', last_state='ca', losses=0, wins=4),
                             fighter('Opponent Two', rating=1500, rank=11),
                             fighter('Opponent Three', rating=1600, rank=6),
                             fighter('Observer', division='Heavyweight', rating=1800)])
        params = '?sport=mma&level=pro&division=Lightweight'
        page = self.page(BASE + params + '&state=ca&q=alex&confidence=high')
        self.assertEqual([r.text for r in page.select('tbody strong')], ['Alex North'])
        comparison = page.select_one('.rr-comparison')
        self.assertIn('Texas', comparison.get_text())
        self.assertIn('3 fighters', comparison.get_text())
        self.assertIn('1547.4', comparison.get_text())
        self.assertIn('Unbeaten in coverage', comparison.get_text())
        self.assertEqual(comparison.get_text(), self.page(BASE + params).select_one('.rr-comparison').get_text())
        self.assertFalse(self.page(BASE + '?sport=mma&level=pro').select('.rr-comparison'))

    def test_watch_list_can_include_a_provisional_fighter_without_a_schedule_rating(self):
        self.entries[:] = [fighter('Hidden Prospect', rank=None, provisional=True, total=1, wins=1,
                                  losses=0, schedule=None, history_url='javascript:alert(1)',
                                  history=[dict(date='2026-12-13', result='W', opponent='Past Opponent',
                                                opponent_record='3-1-0', url='https://example.org/result')])]
        page = self.page(BASE + '?sport=mma&level=pro&division=Lightweight')
        self.assertIn('On the watch list', page.get_text())
        self.assertIn('1542.30', page.select_one('.rr-comparison').get_text())
        self.assertNotIn('Unbeaten in coverage', page.get_text())
        self.assertFalse(page.select('a[href^="javascript:"]'))

    def test_unavailable_or_invalid_archive_never_substitutes_latest(self):
        for path in ('/not-a-date', '/2026-12-19', '?week=invalid', '/2026-12-06'):
            self.assertEqual(self.client.get(BASE + path).status_code, 404)
        self.backend.side_effect = None
        self.backend.return_value = (None, [])
        self.assertEqual(self.client.get(BASE).status_code, 404)
