import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier

from regional_polls import PollStore, matchup_for


class RegionalPollTests(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name, 'regional.db')
        self.store = PollStore(self.path)
        self.matchup = matchup_for('Ada Álvarez', 'Rory Grey')

    def test_identity_tracks_fighters_across_corner_swaps_and_formatting(self):
        swapped = matchup_for('RORY  Grey', ' Ada A\u0301lvarez')
        self.assertEqual(swapped.key, self.matchup.key)
        self.assertEqual(swapped.blue_id, self.matchup.red_id)
        self.assertNotEqual(matchup_for('Ada Álvarez', 'Lee Gray').key, self.matchup.key)

    def test_unconfirmed_lineups_have_no_poll(self):
        for missing in ('', None, 'T.B.D.', 'Opponent TBD', '—', 'Winner of bout 4', 'To Be Announced'):
            with self.subTest(missing=missing):
                self.assertIsNone(matchup_for('Ada', missing))
        self.assertIsNone(matchup_for('Ada', ' ADA '))

    def test_retry_change_and_isolation_across_cards_bouts_and_browsers(self):
        original = self.matchup
        self.assertEqual(self.store.tallies('card-a'), {})
        for _ in range(2):
            self.store.vote('card-a', original, 'cookie-one', original.red_id)
        self.store.vote('card-a', original, 'cookie-two', original.blue_id)
        self.store.vote('card-b', original, 'cookie-one', original.red_id)
        other = matchup_for('Ada Álvarez', 'Lee Gray')
        self.store.vote('card-a', other, 'cookie-one', other.blue_id)

        switched = matchup_for('Rory Grey', 'Ada Álvarez')
        self.store.vote('card-a', switched, 'cookie-one', switched.red_id)
        reopened = PollStore(self.path)
        self.assertEqual(reopened.tallies('card-a', 'cookie-one'), {
            original.key: {'counts': {original.blue_id: 2}, 'pick': original.blue_id},
            other.key: {'counts': {other.blue_id: 1}, 'pick': other.blue_id},
        })
        self.assertEqual(reopened.tallies('card-b')[original.key],
                         {'counts': {original.red_id: 1}, 'pick': None})
        self.assertIsNone(reopened.tallies('card-a', 'third-browser')[original.key]['pick'])

    def test_unrelated_choices_and_missing_browser_are_rejected(self):
        for voter, pick in [('browser', 'some-other-fighter'), ('', self.matchup.red_id)]:
            with self.assertRaises(ValueError):
                self.store.vote('card', self.matchup, voter, pick)
        self.assertEqual(self.store.tallies('card'), {})

    def test_concurrent_first_votes_across_connections_only_count_the_browser_once(self):
        match = self.matchup
        barrier = Barrier(4)

        def cast(pick):
            store = PollStore(self.path)
            barrier.wait(timeout=5)
            store.vote('card', match, 'same-browser', pick)

        with ThreadPoolExecutor(max_workers=4) as executor:
            list(executor.map(cast, [match.red_id, match.blue_id] * 2))
        tally = self.store.tallies('card', 'same-browser')[match.key]
        self.assertEqual(tally['counts'], {tally['pick']: 1})
