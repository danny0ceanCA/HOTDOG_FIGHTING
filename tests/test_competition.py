from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from competition import balance, closeness, rate_week, record_prior
from nationwide_store import NationwideStore
from rating_store import prior_history, public_snapshot, save_changes


def fight(winner='Ann Lee', loser='Bo Lake', method='KO', **fields):
    return dict(winner=winner, loser=loser, method=method, **fields)


def card(*bouts, day='2026-12-19', state='tx', promoter='North Star', level='pro'):
    return dict(date=day, state=state, url=f'https://example.org/{state}/{day}',
                promoter=promoter, level=level, bouts=list(bouts))


def assessed(**fields):
    (show,), _ = rate_week([card(fight(**fields))])
    return show['bouts'][0]['assessment']


class CompetitionTests(TestCase):
    def test_balance_interpolates_in_either_corner(self):
        for chance, points in [(0.5, 100), (.575, 90), (.7, 60), (.8, 30), (.9, 10), (.98, 0)]:
            with self.subTest(chance=chance):
                self.assertAlmostEqual(balance(chance), points)
                self.assertAlmostEqual(balance(1 - chance), points)

    def test_unknowns_get_neutral_marks_and_a_debut_is_explicit(self):
        for missing in [None, '', '1-0', '4-2-1 NC', 'TBD']:
            self.assertEqual(record_prior(missing), (1500, None))
        self.assertEqual(record_prior('0-0-0'), (1500, 0))
        self.assertEqual(record_prior('0-0-4'), (1500, 4))
        self.assertEqual(record_prior('99-0-0'), (1800, 99))
        (show,), _ = rate_week([card(fight())])
        self.assertEqual(show['competition'], dict(
            score=42.75, compared=0, judged=0,
            marks=dict(matchmaking=17.5, strength=12.5, competition=12.5, upset=0, activity=.25)))
        unknown = assessed(loser_record='10-10-0')
        debut = assessed(winner_record='0-0-0', loser_record='10-10-0')
        self.assertEqual(unknown['match'], .5)
        self.assertLess(debut['match'], unknown['match'])
        self.assertIsNone(debut['probability'])

    def test_strong_close_matchups_beat_padding_and_upsets_need_experience(self):
        strong, weak = '8-1-0', '1-8-0'
        even = assessed(winner_record=strong, loser_record=strong)
        padding = assessed(winner_record=strong, loser_record=weak)
        upset = assessed(winner_record=weak, loser_record=strong)
        rookie = assessed(winner_record='0-2-0', loser_record=strong)
        self.assertGreater(even['match'], padding['match'])
        self.assertGreater(even['strength'], padding['strength'])
        self.assertLess(padding['strength'], .5)
        for metric in ('match', 'strength'):
            self.assertAlmostEqual(padding[metric], upset[metric])
        self.assertLess(upset['probability'], .4)
        self.assertGreater(upset['upset'], 0)
        self.assertIsNone(rookie['probability'])
        self.assertEqual((padding['upset'], rookie['upset']), (0, 0))

    def test_beating_better_opposition_moves_elo_further(self):
        def rating_against(record):
            _, changes = rate_week([card(fight(winner_record='3-3-0', loser_record=record))])
            return next(f['rating'] for f in changes['fighters'].values() if f['wins'])

        self.assertGreater(rating_against('9-1-0'), 1516)
        self.assertEqual(rating_against('3-3-0'), 1516)
        self.assertLess(rating_against('1-9-0'), 1516)

    def test_only_the_largest_qualifying_upset_counts(self):
        def points(*bouts):
            (show,), _ = rate_week([card(*bouts)])
            return show['competition']['marks']['upset']

        moderate = fight(winner_record='3-3-0', loser_record='6-2-0')
        large = fight('Cy Bell', 'Di Jay', winner_record='3-3-0', loser_record='10-1-0')
        self.assertGreater(points(moderate), 0)
        self.assertGreater(points(large), points(moderate))
        self.assertEqual(points(moderate, large), points(large))

    def test_full_scores_override_decision_label_and_scale_with_rounds(self):
        split = fight(method='Split decision', round=3)
        self.assertEqual(closeness(split), .8)
        self.assertEqual(closeness(fight(method='Majority decision')), .8)
        self.assertEqual(closeness(dict(split, scores=[[29, 28], [28, 29], [29, 28]])), 1)
        self.assertEqual(closeness(dict(split, scores=[[30, 27], [27, 30], [30, 27]])), 0)
        long = fight(method='Unanimous decision', round=12, scores=[[116, 113]] * 3)
        self.assertAlmostEqual(closeness(long), 9 / 11)
        for scores in ([], [[30, 27]] * 2, [[30, 27], [29, 28], [30, None]], [[125, 120]] * 3):
            self.assertIsNone(closeness(dict(long, scores=scores)))

    def test_finishes_are_neutral_and_activity_is_capped(self):
        def competition(method, count=1):
            bouts = [fight(f'Winner {i}', f'Loser {i}', method, round=1, time='0:08') for i in range(count)]
            (show,), _ = rate_week([card(*bouts)])
            return show['competition']

        plain = competition('Unanimous decision')
        for method in ('KO', 'TKO', 'Submission (armbar)'):
            self.assertEqual(competition(method), plain)
        self.assertGreater(competition('Split decision')['score'], plain['score'])
        self.assertEqual(competition('KO', 21)['marks']['activity'], 5)

    def test_draw_counts_for_both_and_moves_ratings_toward_each_other(self):
        draw = fight(method='Majority draw', winner_record='1-8-0', loser_record='8-1-0')
        (show,), changes = rate_week([card(draw)])
        assessment = show['bouts'][0]['assessment']
        self.assertEqual((assessment['draw'], assessment['contest'], assessment['upset']), (True, 1, 0))
        fighters = {f['name']: f for f in changes['fighters'].values()}
        for f in fighters.values():
            self.assertEqual((f['wins'], f['losses'], f['draws'], f['total']), (0, 0, 1, 1))
        self.assertGreater(fighters['Ann Lee']['rating'], record_prior('1-8-0')[0])
        self.assertLess(fighters['Bo Lake']['rating'], record_prior('8-1-0')[0])

    def test_same_day_results_never_change_opening_odds(self):
        first = fight(winner_record='3-3-0', loser_record='3-3-0')
        second = fight(loser='Cy Bell', loser_record='3-3-0')
        later = fight(loser='Di Jay', loser_record='3-3-0')
        cards = [card(later, day='2026-12-20'), card(first, second)]
        original = deepcopy(cards)
        (early, late), _ = rate_week(cards)
        self.assertEqual(cards, original)
        self.assertEqual([b['assessment']['probability'] for b in early['bouts']], [.5, .5])
        self.assertGreater(late['bouts'][0]['assessment']['probability'], .5)

    def test_profile_travels_but_unlinked_names_stay_in_state(self):
        _, history = rate_week([card(fight('Ánn Lee', winner_id='reg:123'))])
        before = deepcopy(history)
        _, changes = rate_week([card(fight('ANN LEE', winner_id='reg:123'), state='ca')], history)
        self.assertEqual(history, before)
        by_profile = next(f for f in changes['fighters'].values() if f.get('profile'))
        self.assertEqual((by_profile['states'], by_profile['wins']), (['tx', 'ca'], 2))
        self.assertEqual(next(f['losses'] for f in changes['fighters'].values() if f['losses']), 1)
        _, local = rate_week([card(fight('Ann Lee'))], history)
        self.assertEqual(next(f['wins'] for f in local['fighters'].values() if f['wins']), 2)

    def test_distinct_ids_never_merge_and_one_id_cannot_fight_itself(self):
        _, changes = rate_week([card(fight(winner_id='reg:1'), fight(loser='Cy Bell', winner_id='reg:2'))])
        namesakes = [f for f in changes['fighters'].values() if f['name'] == 'Ann Lee']
        self.assertCountEqual([(f['profile'], f['total']) for f in namesakes], [('reg:1', 1), ('reg:2', 1)])
        with self.assertRaises(ValueError):
            rate_week([card(fight(winner_id='reg:1', loser_id='reg:1'))])

    def test_ambiguous_name_does_not_give_the_first_linked_profile_a_third_win(self):
        cards = [card(fight(winner_id=profile, loser=f'Opponent {i}'), day=f'2026-12-1{i}')
                 for i, profile in enumerate([None, 'reg:1', 'reg:2', None])]
        _, changes = rate_week(cards)
        namesakes = [f for f in changes['fighters'].values() if f['name'] == 'Ann Lee']
        self.assertCountEqual([(f.get('profile'), f['wins']) for f in namesakes],
                              [('reg:1', 2), ('reg:2', 1), (None, 1)])


class RatingStoreTests(TestCase):
    def setUp(self):
        root = Path(self.enterContext(TemporaryDirectory()))
        self.store = NationwideStore(root / 'ratings.db', sqlite=True)
        self.store.initialize()

    def save(self, week, *cards, checked=1):
        with self.store.transaction(write=True) as db:
            _, changes = rate_week(cards, prior_history(db, week))
            return save_changes(db, week, checked, str(checked), changes)

    def test_across_new_year_three_appearances_make_fighters_and_promoters_official(self):
        weeks = ['2026-12-20', '2026-12-27', '2027-01-03']
        self.save(weeks[0], card(fight(winner_record='15-0-0'), fight('Cy Bell', 'Di Jay')))
        self.save(weeks[1], card(fight(), day='2026-12-26', promoter='NORTH STAR'))
        self.save(weeks[2], card(fight(weight_class='Lightweight'), day='2027-01-02'))
        with self.store.transaction(write=True) as db:
            db('INSERT INTO nationwide_weekly VALUES (?,1,?,?)', (weeks[2], '{}', '{}'))
        for count, week in enumerate(weeks, 1):
            snapshot, archive = public_snapshot(self.store, week)
            self.assertEqual(archive, weeks[::-1])
            self.assertEqual(snapshot['has_issue'], count == 3)
            people = {row['name']: row for row in snapshot['fighters']}
            winner = people['Ann Lee']
            promoter, = snapshot['promoters']
            self.assertEqual((winner['total'], promoter['cards'], promoter['total']), (count, count, count + 1))
            for row in [winner, promoter]:
                self.assertEqual((row['provisional'], row['rank']), (count < 3, 1 if count == 3 else None))
                self.assertEqual(row['first_seen'], '2026-12-19')
            self.assertEqual(winner['weight_class'], 'Lightweight' if count == 3 else '')
            self.assertEqual(people['Cy Bell']['total'], 1)
            self.assertEqual(people['Cy Bell']['change'], 0)
            if count > 1:
                self.assertGreater(winner['change'], 0)
                self.assertEqual(winner['change'], round(winner['rating'] - previous, 2))
            previous = winner['rating']
        self.assertEqual(public_snapshot(self.store)[0], snapshot)

    def test_same_profile_separate_pools_and_unknown_level_stays_provisional(self):
        pools = [('mma', 'pro'), ('mma', 'amateur'), ('boxing', 'pro'), ('mma', 'unknown')]
        cards = []
        for day in ('2026-12-17', '2026-12-18', '2026-12-19'):
            bouts = [fight(sport=sport, level=level, winner_id='reg:1', weight_class='Lightweight')
                     for sport, level in pools]
            cards.append(card(*bouts, day=day, promoter='TBD'))
        self.save('2026-12-20', *cards)
        snapshot, _ = public_snapshot(self.store)
        self.assertEqual(snapshot['promoters'], [])
        winners = {(f['sport'], f['level']): f for f in snapshot['fighters'] if f['wins']}
        self.assertCountEqual(winners, pools)
        for (sport, level), person in winners.items():
            self.assertEqual(person['total'], 3)
            self.assertEqual(person['rank'], None if level == 'unknown' else 1)
            self.assertEqual(person['provisional'], level == 'unknown')

    def test_official_ties_share_rank_and_provisional_leaders_cannot_displace_them(self):
        cards = [card(fight(weight_class='Lightweight'), fight('Cy Bell', 'Di Jay', weight_class='Lightweight'), day=day)
                 for day in ('2026-12-17', '2026-12-18', '2026-12-19')]
        cards.append(card(fight('Eve Kay', 'Fran Ray', winner_record='40-0-0', weight_class='Lightweight'),
                          day='2026-12-20'))
        self.save('2026-12-20', *cards)
        snapshot, _ = public_snapshot(self.store)
        rows = snapshot['fighters']
        self.assertGreater(rows[4]['rating'], rows[0]['rating'])
        self.assertEqual([(r['name'], r['rank']) for r in rows], [
            ('Ann Lee', 1), ('Cy Bell', 1), ('Bo Lake', 3), ('Di Jay', 3), ('Eve Kay', None), ('Fran Ray', None)])

    def test_revisions_replace_instead_of_adding_and_stale_writes_cannot_restore_removed_rows(self):
        week = '2026-12-20'
        self.assertEqual(public_snapshot(self.store), (None, []))
        self.assertEqual(self.save(week, card(fight(), fight('Cy Bell', 'Di Jay'))), 1)
        self.assertEqual(self.save(week, card(fight()), checked=2), 1)
        self.assertEqual(self.save(week, card(fight('Cy Bell', 'Di Jay')), checked=1), 0)
        snapshot, _ = public_snapshot(self.store)
        self.assertCountEqual([f['name'] for f in snapshot['fighters']], ['Ann Lee', 'Bo Lake'])
        self.assertEqual(snapshot['promoters'][0]['total'], 1)
        self.assertEqual(public_snapshot(self.store, '2026-12-13'), (None, [week]))
        self.assertEqual(self.save(week, checked=3), 1)
        self.assertEqual(public_snapshot(self.store), (None, []))
        with self.store.transaction() as db:
            self.assertEqual(prior_history(db, '2026-12-27'), dict(fighters={}, promoters={}))
