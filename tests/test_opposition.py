from copy import deepcopy
from unittest import TestCase

from competition import rate_week, record_prior
from opposition import qualified


def bout(winner, loser, **fields):
    base = dict(winner=winner, loser=loser, winner_id='reg:' + winner, loser_id='reg:' + loser,
                sport='mma', level='pro', method='Decision', weight_class='155 lbs')
    return dict(base, **fields)


def show(day, *bouts, state='tx'):
    date = f'2026-12-{day:02}'
    return dict(date=date, state=state, url=f'https://example.org/{state}/{date}', bouts=list(bouts))


def past(opponent, day=1, **fields):
    date = f'2026-11-{day:02}'
    base = dict(date=date, opponent=opponent, opponent_id='reg:' + opponent, result='W',
                url=f'https://example.org/{date}', sport='mma', level='pro', weight_class='Lightweight')
    return dict(base, **fields)


def evidence(*bouts, **fields):
    return dict(bouts=list(bouts), url='https://example.org/profile', **fields)


def person(history, name='Ann'):
    return history['fighters']['mma/pro/reg:' + name]


class OpponentRatingTests(TestCase):
    def test_secondary_profile_is_promoted_with_earlier_fights_at_first_appearance(self):
        earlier = evidence(past('Cy', 2), past('Dee', 3), opponent=True)
        _, results = rate_week([show(12, bout('Bo', 'Fox'))], refreshes={'mma/pro/reg:Bo': earlier})
        fighter = person(results, 'Bo')
        self.assertEqual((fighter['total'], fighter['history_count']), (3, 2))
        self.assertTrue(qualified(fighter))

    def test_primary_profile_can_arrive_after_its_verified_alias(self):
        _, start = rate_week([show(5, bout('Ann', 'Bo', winner_id='other:Ann'))])
        _, next_week = rate_week([show(12, bout('Ann', 'Cy', winner_evidence=evidence(alias='other:Ann')))],
                                 start)
        winner = next_week['fighters']['mma/pro/other:Ann']
        self.assertEqual((winner['wins'], winner['aliases']), (2, ['reg:Ann']))
        self.assertNotIn('mma/pro/reg:Ann', next_week['fighters'])

    def test_inactive_winner_moves_when_former_opponent_wins_in_another_state(self):
        _, opening = rate_week([show(5, bout('Ann', 'Bo'), bout('Cy', 'Dee'))])
        original = deepcopy(opening)
        before = person(opening)
        self.assertIsNone(before['schedule'])
        _, later = rate_week([show(12, bout('Bo', 'Eve'), state='ca')], opening)
        after = person(later)
        self.assertGreater(after['rating'], before['rating'])
        self.assertEqual(after['schedule'], round(record_prior('1-0-0')[0], 2))
        self.assertEqual(after['linked_states'], ['ca', 'tx'])
        for field in ('wins', 'losses', 'total', 'form', 'history', 'last_seen', 'last_state', 'source_url'):
            self.assertEqual(before[field], after[field])
        self.assertNotIn('mma/pro/reg:Cy', later['fighters'])
        self.assertEqual(opening, original)

    def test_opponent_chain_propagates_three_steps_with_decaying_influence(self):
        cards = [show(day, bout(left, right)) for day, (left, right) in enumerate(
            [('Ann', 'Bo'), ('Bo', 'Cy'), ('Cy', 'Dee'), ('Dee', 'Eve'), ('Eve', 'Fox')], 1)]
        ratings = []
        for end in range(1, len(cards) + 1):
            _, changes = rate_week(cards[:end])
            ratings.append(person(changes)['rating'])
        first, second, third, fourth = [b - a for a, b in zip(ratings, ratings[1:])]
        self.assertGreater(first, 0)
        self.assertAlmostEqual(second, first * .4, places=4)
        self.assertAlmostEqual(third, second * .4, places=4)
        self.assertEqual(fourth, 0)

    def test_one_rival_cannot_supply_their_own_schedule_or_raise_confidence(self):
        cards = [show(day, bout('Ann', 'Bo'), state='tx' if day % 2 else 'ca') for day in range(1, 7)]
        _, history = rate_week(cards)
        for fighter in history['fighters'].values():
            self.assertEqual((fighter['total'], fighter['rated_opponents']), (6, 0))
            self.assertIsNone(fighter['schedule'])
            self.assertEqual(fighter['rating'], fighter['form'])
            self.assertEqual(fighter['confidence'], 'Low')

    def test_rematches_do_not_give_one_opponent_extra_votes(self):
        cards = [show(1, bout('Ann', 'Bo', loser_record='4-1-0')),
                 show(2, bout('Ann', 'Bo')), show(3, bout('Ann', 'Cy', loser_record='1-4-0'))]
        _, history = rate_week(cards)
        winner = person(history)
        self.assertEqual((winner['schedule'], winner['rated_opponents'], winner['confidence']),
                         (1500, 2, 'Medium'))

    def test_high_confidence_needs_independent_interstate_links_and_known_opposition(self):
        def assess(crossings, established):
            bouts = []
            for i in range(6):
                earlier = past(f'Else {i}', state='ca' if i < crossings else 'tx')
                rival = evidence(earlier) if i < established else None
                bouts.append(show(i + 1, bout('Ann', f'Rival {i}', loser_evidence=rival)))
            return person(rate_week(bouts)[1])

        self.assertEqual(assess(0, 6)['confidence'], 'Medium')
        self.assertEqual(assess(1, 6)['confidence'], 'Medium')
        self.assertEqual(assess(2, 2)['confidence'], 'Medium')
        high = assess(2, 3)
        self.assertEqual((high['confidence'], high['rated_opponents']), ('High', 3))
        self.assertEqual((high['linked_states'], high['last_state']), (['ca', 'tx'], 'tx'))

    def test_identical_records_can_have_different_opposition_and_opening_odds(self):
        def schedule(prefix, record):
            return evidence(*(past(prefix + str(i), i, opponent_record=record) for i in range(1, 4)))

        contest = bout('Ann', 'Bo', winner_record='3-0-0', loser_record='3-0-0',
                       winner_evidence=schedule('Strong', '7-1-0'), loser_evidence=schedule('Weak', '1-7-0'))
        (scored,), changes = rate_week([show(5, contest)])
        winner, loser = person(changes), person(changes, 'Bo')
        self.assertEqual(winner['initial'], loser['initial'])
        self.assertEqual(winner['initial'], record_prior('3-0-0')[0])
        self.assertGreater(scored['bouts'][0]['assessment']['probability'], .5)
        self.assertGreater(winner['schedule'], loser['schedule'])
        self.assertNotIn('winner_evidence', scored['bouts'][0])


class DatedHistoryTests(TestCase):
    def test_import_requires_prior_dated_results_for_the_right_profile_and_pool(self):
        valid = past('Eve')
        invalid = [dict(date='2026-12-05'), dict(date='2026-12-06'), dict(date='2026-11-31'),
                   dict(date=None), dict(opponent_id='reg:Ann'), dict(opponent_id='other:Ann'),
                   dict(opponent_id=''), dict(result='NC'), dict(sport='boxing'), dict(level='amateur'),
                   dict(url='')]
        source = evidence(valid, dict(valid), *(past(f'Other {i}', **edit) for i, edit in enumerate(invalid)),
                          alias='other:Ann')
        cards = [show(5, bout('Ann', 'Bo', winner_evidence=source))]
        original = deepcopy(cards)
        _, changes = rate_week(cards)
        winner = person(changes)
        self.assertEqual(cards, original)
        self.assertEqual((winner['total'], winner['history_count'], winner['wins']), (2, 1, 2))
        self.assertEqual([b['opponent'] for b in winner['history']], ['Eve', 'Bo'])
        self.assertEqual(winner['history_url'], source['url'])
        self.assertFalse(qualified(winner))

    def test_conflicting_prior_results_without_any_valid_history_are_skipped(self):
        conflict = evidence(past('Eve'), past('Eve', result='L'))
        _, changes = rate_week([show(5, bout('Ann', 'Bo', winner_evidence=conflict))])
        winner = person(changes)
        self.assertEqual((winner['history_count'], winner['total'], winner['initial']), (0, 1, 1500))

    def test_two_profiles_and_a_seed_tally_cannot_count_one_bout_three_times(self):
        ann = evidence(past('Bo'))
        bo = evidence(past('Ann', result='L'))
        rematch = bout('Bo', 'Ann', winner_evidence=bo, loser_evidence=ann,
                       winner_record='0-1-0', loser_record='1-0-0')
        _, history = rate_week([show(5, rematch)])
        for row in history['fighters'].values():
            self.assertEqual((row['total'], row['wins'], row['losses']), (2, 1, 1))
            self.assertIsNone(row['schedule'])
        # A third fighter meeting Bo sees one previous win and one loss.
        _, later = rate_week([show(12, bout('Cy', 'Bo', loser_evidence=bo))], history)
        self.assertEqual(person(later, 'Cy')['schedule'], 1500)
        self.assertEqual(person(later, 'Bo')['history_count'], 1)

    def test_refresh_of_an_inactive_fighter_respects_first_show_cutoff_and_official_result(self):
        _, previous = rate_week([show(5, bout('Ann', 'Bo'))])
        prior = deepcopy(previous)
        refresh = evidence(past('Cy', date='2026-12-08', result='D', state='ca', weight_class='145 lbs'),
                           past('Bo', date='2026-12-05', result='L'), past('Dee', date='2026-12-12'),
                           past('Eve', date='2026-12-13'))
        cards = [show(14, bout('Fox', 'Gia')), show(12, bout('Harper', 'Jay'))]
        _, changes = rate_week(cards, previous, refreshes={'mma/pro/reg:Ann': refresh})
        row = person(changes)
        self.assertEqual((row['wins'], row['losses'], row['draws'], row['history_count']), (1, 0, 1, 1))
        self.assertEqual((row['last_seen'], row['last_state'], row['division']),
                         ('2026-12-08', 'ca', 'Featherweight'))
        self.assertEqual(previous, prior)

    def test_only_prior_bouts_before_the_first_show_overlap_the_opening_record(self):
        _, history = rate_week([show(5, bout('Ann', 'Bo', winner_record='1-0-0'))])

        def odds(day):
            extra = evidence(past('Cy', date=day))
            fight = bout('Ann', 'Dee', winner_evidence=extra, loser_record='1-2-0')
            (scored,), _ = rate_week([show(12, fight)], history)
            return scored['bouts'][0]['assessment']['probability']

        # The same November fight could already account for the opening 1-0.
        # A later result in the gap between the two shows cannot.
        self.assertIsNone(odds('2026-11-20'))
        self.assertGreater(odds('2026-12-08'), .5)

    def test_alias_reuses_identity_across_states_but_never_across_disciplines(self):
        _, history = rate_week([show(5, bout('Ann', 'Bo', winner_evidence=evidence(alias='other:Ann')))])
        _, changes = rate_week([show(12, bout('Anne', 'Cy', winner_id='other:Ann'),
                                    bout('Anne', 'Dee', sport='boxing', winner_id='other:Ann',
                                         weight_class='135 lbs'), state='ca')], history)
        self.assertEqual(person(changes)['wins'], 2)
        self.assertEqual(person(changes)['states'], ['tx', 'ca'])
        boxer = changes['fighters']['boxing/pro/other:Ann']
        self.assertEqual((boxer['wins'], boxer['division']), (1, 'Lightweight'))

    def test_historical_opponent_links_by_verified_alias_and_never_by_name_alone(self):
        opening = bout('Ann', 'Bo', winner_evidence=evidence(past('Cy')))
        _, history = rate_week([show(5, opening)])
        self.assertIsNone(person(history)['schedule'])
        namesake = bout('Cy', 'Dee', winner_id='other:Cy')
        _, unrelated = rate_week([show(12, namesake, state='ca')], history)
        self.assertNotIn('mma/pro/reg:Ann', unrelated['fighters'])
        verified = dict(namesake, winner_evidence=evidence(alias='reg:Cy'))
        _, linked = rate_week([show(12, verified, state='ca')], history)
        self.assertEqual(person(linked)['rated_opponents'], 1)
        self.assertGreater(person(linked)['schedule'], 1500)
        self.assertEqual(person(linked)['linked_states'], ['ca', 'tx'])

    def test_verified_history_counts_but_qualification_also_requires_level_and_class(self):
        prior = evidence(past('Cy'), past('Dee', 2, result='D'))
        for label, division, official in [('135 lbs', 'Bantamweight', True), ('Lightweight', 'Lightweight', True),
                                          ('160 lbs', '', False), ('Catchweight', '', False)]:
            with self.subTest(label=label):
                _, changes = rate_week([show(5, bout('Ann', 'Bo', winner_evidence=prior, weight_class=label))])
                row = person(changes)
                self.assertEqual((row['division'], row['total'], qualified(row)), (division, 3, official))
                self.assertFalse(qualified(dict(row, level='unknown')))
