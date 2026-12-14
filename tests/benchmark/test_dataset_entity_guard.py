"""Entity guard against the full hand-written dataset (no ML models needed)."""

from __future__ import annotations

from caching.application.entity_guard import extract_critical_entities as ex
from tests.benchmark.dataset import ENTITY_TRAPS, INTENT_TRAPS, SAFE_PAIRS


def _match(a: str, b: str) -> bool:
    return ex(a).matches(ex(b))


def test_entity_traps_are_all_rejected():
    leaked = [(a, b, c) for a, b, c in ENTITY_TRAPS if _match(a, b)]
    assert not leaked, f"entity guard let {len(leaked)} traps through: {leaked}"


def test_safe_paraphrases_are_not_over_rejected():
    rejected = [(a, b, c) for a, b, c in SAFE_PAIRS if not _match(a, b)]
    assert not rejected, f"entity guard wrongly rejected {len(rejected)} safe pairs: {rejected}"


def test_intent_traps_are_out_of_scope_for_the_entity_guard():
    """Documented limitation: no entities to compare, so the guard cannot catch these.
    Catching them is the revalidation model's job (see run_benchmark.py)."""
    caught = [p for p in INTENT_TRAPS if not _match(p[0], p[1])]
    assert caught == []
