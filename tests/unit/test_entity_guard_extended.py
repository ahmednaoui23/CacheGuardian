"""Coverage added after the larger benchmark exposed gaps in the entity guard."""

from __future__ import annotations

import pytest

from caching.application.entity_guard import extract_critical_entities as ex


@pytest.mark.parametrize(
    "a,b",
    [
        ("Livraison le 2024-05-01", "Livraison le 2024-05-02"),
        ("Refund of $50?", "Refund of $500?"),
        ("Orders this month", "Orders last month"),
        ("Revenue for Q1", "Revenue for Q3"),
        ("Where is invoice INV-20931?", "Where is invoice INV-20932?"),
        ("Ventes de mars", "Ventes d'avril"),
        ("Report for January", "Report for February"),
    ],
)
def test_pairs_that_differ_are_not_matching(a, b):
    assert not ex(a).matches(ex(b))


def test_same_entities_still_match_across_languages_of_phrasing():
    assert ex("Where is invoice INV-20931?").matches(ex("I never got invoice INV-20931"))


def test_may_the_verb_is_not_treated_as_a_month():
    assert ex("May I change my address?").is_empty()
