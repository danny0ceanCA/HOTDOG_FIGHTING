from unittest import TestCase

from divisions import division_for


class DivisionTests(TestCase):
    def test_same_limit_means_different_classes_by_sport(self):
        for pounds, mma, boxing in [
            (105, 'Atomweight', 'Minimumweight'),
            (115, 'Strawweight', 'Super Flyweight'),
            (135, 'Bantamweight', 'Lightweight'),
            (154, '', 'Super Welterweight'),
            (155, 'Lightweight', ''),
            (160, '', 'Middleweight'),
            (175, '', 'Light Heavyweight'),
            (200, '', 'Cruiserweight'),
            (265, 'Heavyweight', ''),
        ]:
            with self.subTest(limit=pounds):
                self.assertEqual(division_for('mma', f'{pounds} lbs'), mma)
                self.assertEqual(division_for('boxing', f'{pounds} lbs'), boxing)

    def test_named_and_numeric_reports_share_a_division(self):
        for sport, labels, expected in [
            ('mma', ['205 lb', 'Light Heavyweight', 'light-heavyweight'], 'Light Heavyweight'),
            ('MMA', [' 145.00 LBS ', 'Featherweight'], 'Featherweight'),
            ('boxing', ['122 pounds', 'Super Bantamweight', 'Jr. Featherweight'], 'Super Bantamweight'),
            ('boxing', ['130 lb.', 'Junior Lightweight', 'Super‑Featherweight'], 'Super Featherweight'),
            ('boxing', ['140 lbs', 'Light Welterweight', 'Jr Welterweight'], 'Super Lightweight'),
            ('boxing', ['154 lbs', 'Light Middleweight', 'Junior Middleweight'], 'Super Welterweight'),
        ]:
            for label in labels:
                with self.subTest(sport=sport, label=label):
                    self.assertEqual(division_for(sport, label), expected)
                    self.assertEqual(division_for(sport, expected), expected)

    def test_optional_mma_divisions_require_a_name_even_at_a_recognized_limit(self):
        # Ignite Fights 115 reported Super-welterweight. Other sheets in the
        # same week listed 175 lbs without distinguishing it from a catchweight.
        self.assertEqual(division_for('mma', 'Super-welterweight'), 'Super Welterweight')
        for label in ('Super Lightweight', 'Super Middleweight', 'Cruiserweight', 'Super Heavyweight'):
            self.assertEqual(division_for('mma', label), label)
        for pounds in (130, 140, 150, 154, 160, 165, 168, 175, 180, 190, 195, 225):
            self.assertEqual(division_for('mma', f'{pounds} lbs'), '')

    def test_no_guessing_from_nonstandard_values_or_qualifiers(self):
        for label in [None, '', {}, 155, '155', '155 kg', '155.5 lbs', '154.999 lbs', '156 lb',
                      'unknown', 'Openweight', 'Catchweight', 'Catchweight 155 lbs', '155 lbs catchweight',
                      'Lightweight / Welterweight', 'Lightweight (170 lbs)', 'pending Lightweight',
                      '145-155 lbs', '155+ lbs', 'weighed 155 lbs', '145 lbs · 3 rounds']:
            with self.subTest(label=label):
                self.assertEqual(division_for('mma', label), '')
        self.assertEqual(division_for('boxing', 'Heavyweight'), 'Heavyweight')
        for label in ('201 lbs', '224 lbs', '250 lbs'):
            self.assertEqual(division_for('boxing', label), '')

    def test_unsupported_sport_and_sport_specific_aliases(self):
        for sport in [None, '', 'kickboxing', 'boxing / mma', 'muay thai']:
            self.assertEqual(division_for(sport, 'Lightweight'), '')
            self.assertEqual(division_for(sport, '135 lbs'), '')
        for label in ('Junior Middleweight', 'Super Flyweight', 'Minimumweight', 'Bridgerweight'):
            self.assertEqual(division_for('mma', label), '')
