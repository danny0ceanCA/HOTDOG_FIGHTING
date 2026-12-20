from copy import deepcopy
from unittest import TestCase

from regional_comparison import comparisons


def fighter(name, **changes):
    row = dict(name=name, sport='mma', level='pro', division='Lightweight', wins=1, losses=0, draws=0,
               total=1, last_state='tx', rating=1516, schedule=1500, confidence='Low', rank=None,
               history_count=0, history=[])
    return dict(row, **changes)


def result(name, **changes):
    row = dict(opponent=name, result='W', date='2026-12-12',
               url='https://example.org/results', opponent_record='2-1-0')
    return dict(row, **changes)


class ComparisonTests(TestCase):
    def test_require_one_defined_sport_level_and_division(self):
        empty = dict(states=[], unbeaten=[], watch=[])
        self.assertEqual(comparisons([]), empty)
        for field, value in [('sport', 'boxing'), ('level', 'amateur'), ('division', 'Featherweight')]:
            self.assertEqual(comparisons([fighter('Ann'), fighter('Bo', **{field: value})]), empty)
        for field, value in [('division', ''), ('division', 'Catchweight'), ('level', 'unknown'),
                             ('sport', 'kickboxing')]:
            self.assertEqual(comparisons([fighter('Ann', **{field: value})]), empty)

    def test_only_latest_verified_host_counts_and_duplicate_rows_do_not_make_a_group(self):
        rows = [fighter('Ann', last_state='ca', states=['tx', 'ca'], linked_states=['tx']),
                fighter('Bo', last_state=None, states=['tx']), fighter('Cy'), fighter('Di')]
        self.assertEqual(comparisons(rows + [deepcopy(rows[-1])])['states'], [])
        rows.extend([fighter('Eve', rating=None), fighter('Min', rating=float('nan'))])
        self.assertEqual(comparisons(rows)['states'], [])
        rows.extend([fighter('Ken', profile='reg:1'), fighter('Ken', profile='reg:2')])
        state, = comparisons(rows)['states']
        self.assertEqual((state['code'], state['count']), ('tx', 4))

    def test_small_sample_adjustment_affects_state_order_but_not_displayed_means(self):
        rows = []
        for code, count, rating, ranked in [('tx', 3, 1620, 3), ('ca', 6, 1600, 3), ('nm', 12, 1420, 6)]:
            rows.extend(fighter(f'{code} {i}', last_state=code, rating=rating, rank=i + 1 if i < ranked else None)
                        for i in range(count))
        # Division mean 1500. Texas adjusts to 1560, California to 1566.67.
        original = deepcopy(rows)
        states = comparisons(rows)['states']
        self.assertEqual(rows, original)
        self.assertEqual(states, [
            dict(code='ca', count=6, rating=1600, ranked=3, confidence='Medium'),
            dict(code='tx', count=3, rating=1620, ranked=3, confidence='Low'),
            dict(code='nm', count=12, rating=1420, ranked=6, confidence='High')])
        self.assertEqual(comparisons(reversed(rows))['states'], states)
        for row in rows:
            row['rank'] = None
        self.assertTrue(all(state['confidence'] == 'Low' for state in comparisons(rows)['states']))

    def test_unbeaten_requires_tracked_wins_and_known_schedule(self):
        first = fighter('Ann', schedule=1610, draws=1, total=2)
        second = fighter('Bo', schedule=1520, wins=4, total=4)
        third = fighter('Cy', schedule=1520)
        excluded = [fighter('Debut', wins=0, total=0), fighter('Draw', wins=0, draws=1),
                    fighter('Lost', losses=1), fighter('Also lost', history=[result('Ray', result='L')]),
                    fighter('Seed loss', seed_record='3-1-0'), fighter('Unclear', schedule=None),
                    fighter('Missing', schedule=float('nan'))]
        self.assertEqual(comparisons([third, second, first] + excluded)['unbeaten'], [first, second, third])

    def test_watch_rewards_distinct_documented_wins_outside_the_top_ten(self):
        a = result('Alex')
        b = result('Bella', opponent_record='5-1-0', date='2026-10-17', weight_class='155 lbs')
        two = fighter('Two wins', wins=2, total=2, history=[a, b], schedule=1510)
        one = fighter('One win', rank=11, history=[a, dict(a)], schedule=1580)
        unscored = fighter('Known win', history=[a], schedule=None)
        ranked = fighter('Top ten', rank=10, history=[a, b], schedule=1650)
        rows = [ranked, one, unscored, two]
        self.assertEqual(comparisons(rows)['watch'], [two, one, unscored])
        self.assertIsNone(unscored['schedule'])

    def test_no_watch_from_missing_evidence_or_wrong_pool(self):
        for change in [dict(result='L'), dict(result='D'), dict(url=''), dict(opponent=''), dict(date=''),
                       dict(sport='boxing'), dict(level='amateur'), dict(division='Bantamweight'),
                       dict(weight_class='160 lbs'), dict(opponent_record='2-0-0'), dict(opponent_record='2-2-0'),
                       dict(opponent_record='1-4-1'), dict(opponent_record='5-0'), dict(opponent_record=None)]:
            with self.subTest(change=change):
                row = fighter('Test', history=[result('Other', **change)], schedule=1800)
                self.assertEqual(comparisons([row])['watch'], [])
