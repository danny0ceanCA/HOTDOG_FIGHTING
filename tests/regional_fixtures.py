"""Regional events at specific points in their publication history."""
from unittest.mock import patch

from amateur_coverage import COVERAGE, HIVE_5_ORIGINAL_BOUTS


def hive_before_results():
    """Use the announced card for tests that edit matchups or take votes."""
    slug = 'battle-at-the-hive-5'
    card = dict(COVERAGE[slug], bouts=list(HIVE_5_ORIGINAL_BOUTS),
                club_title_bout=('John Parreira', 'Daniel Stonefield'))
    # An archive is also a fallback for an empty feed, even without lineup_final.
    for field in ('archived_lineup', 'lineup_final', 'lineup_note'):
        card.pop(field, None)
    return patch.dict(COVERAGE, {slug: card})
