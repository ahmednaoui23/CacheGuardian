"""Run the full benchmark with the real models (needs sentence-transformers, downloads models).

    PYTHONPATH=. python tests/benchmark/run_benchmark.py
    PYTHONPATH=. python tests/benchmark/run_benchmark.py --cross-encoder cross-encoder/quora-distilroberta-base

Compares three things on the same pairs: a plain semantic cache (similarity only),
the entity guard, and the entity guard plus a cross-encoder. Writes BENCHMARK_RESULTS.md.
"""

from __future__ import annotations

import argparse
import math
import pathlib

from caching.application.entity_guard import extract_critical_entities
from revalidation.infrastructure.cross_encoder_adapter import predict_raw_scores
from tests.benchmark.dataset import ENTITY_TRAPS, INTENT_TRAPS, SAFE_PAIRS
from tests.benchmark.evaluation import Row, render_markdown, summarize

DEFAULT_CROSS_ENCODERS = [
    "cross-encoder/ms-marco-MiniLM-L-6-v2",
    "cross-encoder/quora-distilroberta-base",
]


def sigmoid(x: float) -> float:
    return 1 / (1 + math.exp(-x))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--embedding-model", default="sentence-transformers/all-MiniLM-L6-v2")
    ap.add_argument("--cross-encoder", action="append", dest="cross_encoders")
    ap.add_argument("--threshold", type=float, default=0.85)
    ap.add_argument("--min-conf", type=float, default=0.7)
    ap.add_argument("--out", default="BENCHMARK_RESULTS.md")
    ap.add_argument("--verbose", action="store_true", help="print every pair with its scores")
    args = ap.parse_args()
    ce_names = args.cross_encoders or DEFAULT_CROSS_ENCODERS

    from sentence_transformers import CrossEncoder, SentenceTransformer

    pairs = (
        [(a, b, c, "entity") for a, b, c in ENTITY_TRAPS]
        + [(a, b, c, "intent") for a, b, c in INTENT_TRAPS]
        + [(a, b, c, "safe") for a, b, c in SAFE_PAIRS]
    )

    print(f"Embedding model: {args.embedding_model}")
    embedder = SentenceTransformer(args.embedding_model)
    ea = embedder.encode([p[0] for p in pairs], normalize_embeddings=True)
    eb = embedder.encode([p[1] for p in pairs], normalize_embeddings=True)
    sims = (ea * eb).sum(axis=1)

    rows = [
        Row(
            a=a,
            b=b,
            category=c,
            group=g,
            sim=float(sims[i]),
            entities_match=extract_critical_entities(a).matches(extract_critical_entities(b)),
        )
        for i, (a, b, c, g) in enumerate(pairs)
    ]

    for name in ce_names:
        print(f"Cross-encoder: {name}")
        model = CrossEncoder(name)
        raw = predict_raw_scores(model, [(r.a, r.b) for r in rows])
        for r, score in zip(rows, raw, strict=True):
            r.ce_conf[name] = sigmoid(float(score))

    summary = summarize(rows, threshold=args.threshold, min_conf=args.min_conf, ce_models=ce_names)
    report = render_markdown(summary, threshold=args.threshold, min_conf=args.min_conf)
    print("\n" + report)

    if args.verbose:
        print(
            "group  sim   entities  "
            + "  ".join(n.split("/")[-1][:14] for n in ce_names)
            + "  | pair"
        )
        for r in rows:
            ces = "  ".join(f"{r.ce_conf[n]:.2f}".ljust(14) for n in ce_names)
            print(f"{r.group:6} {r.sim:.2f}  {str(r.entities_match):8}  {ces}| {r.a}  <>  {r.b}")

    pathlib.Path(args.out).write_text(report, encoding="utf-8")
    print(f"Wrote {args.out}")


if __name__ == "__main__":
    main()
