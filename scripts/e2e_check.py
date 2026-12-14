"""End-to-end check against a RUNNING stack (docker compose up).

    python scripts/e2e_check.py

Sends four questions and checks each decision. Run it twice: the first run fills the cache,
the second run shows hits for everything that should hit. The point is the last step:
a different year must never be served from the cache.
"""

from __future__ import annotations

import argparse
import sys

import httpx

STEPS = [
    # (label, question, expected cache_hit values allowed)
    ("original question", "Quel est le tarif de l'offre Pro en 2023 ?", {True, False}),
    ("same question again", "Quel est le tarif de l'offre Pro en 2023 ?", {True}),
    ("paraphrase, same year", "Combien coûte l'offre Pro en 2023 ?", {True}),
    ("same wording, other year", "Quel est le tarif de l'offre Pro en 2024 ?", {False}),
]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default="http://localhost:8000")
    args = ap.parse_args()

    failures = 0
    with httpx.Client(base_url=args.base_url, timeout=300) as c:
        for label, question, allowed in STEPS:
            r = c.post("/ask", json={"question": question})
            if r.status_code != 200:
                print(f"[ERROR] {label}: HTTP {r.status_code} {r.text}")
                failures += 1
                continue
            d = r.json()
            ok = d["cache_hit"] in allowed
            failures += 0 if ok else 1
            sim = d.get("similarity_score")
            rev = d.get("revalidation_score")
            print(
                f"[{'OK' if ok else 'FAIL'}] {label:26} hit={d['cache_hit']!s:5} "
                f"decision={d['decision']:12} sim={sim if sim is None else round(sim, 3)} "
                f"reval={rev if rev is None else round(rev, 3)} {d['latency_ms']:.0f}ms"
            )
    print("\nAll checks passed." if not failures else f"\n{failures} check(s) failed.")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
