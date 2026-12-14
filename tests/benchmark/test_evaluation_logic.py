"""The benchmark's own decision logic, checked with fake scores."""

from __future__ import annotations

from tests.benchmark.evaluation import Row, is_hit, summarize


def _row(sim, ent, ce=None, group="entity"):
    return Row(
        "a",
        "b",
        "t",
        group,
        sim=sim,
        entities_match=ent,
        ce_conf={"m": ce} if ce is not None else {},
    )


def test_low_similarity_is_never_a_hit():
    assert not is_hit(_row(0.5, True), threshold=0.85, use_entities=True)


def test_entity_mismatch_blocks_when_guard_enabled_only():
    r = _row(0.95, False)
    assert is_hit(r, threshold=0.85, use_entities=False)
    assert not is_hit(r, threshold=0.85, use_entities=True)


def test_cross_encoder_threshold_applies():
    r = _row(0.95, True, ce=0.4)
    assert is_hit(r, threshold=0.85, use_entities=True)
    assert not is_hit(r, threshold=0.85, use_entities=True, ce_model="m", min_conf=0.7)


def test_summarize_counts_per_group():
    rows = [
        _row(0.95, False, ce=0.9, group="entity"),
        _row(0.95, True, ce=0.9, group="intent"),
        _row(0.95, True, ce=0.9, group="safe"),
    ]
    s = summarize(rows, threshold=0.85, min_conf=0.7, ce_models=["m"])
    assert s[0]["entity"] == (1, 1)  # plain cache: false positive
    assert s[1]["entity"] == (0, 1)  # entity guard blocks it
    assert s[1]["intent"] == (1, 1)  # but cannot see the intent trap
    assert s[2]["safe"] == (1, 1)
