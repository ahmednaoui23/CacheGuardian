"""predict_raw_scores must work with any sentence-transformers keyword spelling."""

from __future__ import annotations

from revalidation.infrastructure.cross_encoder_adapter import predict_raw_scores


class _Plain:
    def predict(self, pairs):
        return [1.5 for _ in pairs]


class _NewKw:
    def predict(self, pairs, activation_fn=None):
        assert activation_fn is not None
        return [2.5 for _ in pairs]


class _OldKw:
    def predict(self, pairs, activation_fct=None):
        assert activation_fct is not None
        return [3.5 for _ in pairs]


def test_plain_model_falls_back():
    assert predict_raw_scores(_Plain(), [("a", "b")], identity=None)[0] == 1.5


def test_new_keyword():
    assert predict_raw_scores(_NewKw(), [("a", "b")], identity=object())[0] == 2.5


def test_old_keyword():
    assert predict_raw_scores(_OldKw(), [("a", "b")], identity=object())[0] == 3.5
