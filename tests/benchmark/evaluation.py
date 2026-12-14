"""Pure evaluation logic for the benchmark: decides hit/miss per pair and summarizes.

Kept free of any ML import so it can be unit-tested with fake scores.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Row:
    a: str
    b: str
    category: str
    group: str  # "entity" | "intent" | "safe"
    sim: float
    entities_match: bool
    ce_conf: dict[str, float] = field(default_factory=dict)


def is_hit(
    row: Row,
    *,
    threshold: float,
    use_entities: bool,
    ce_model: str | None = None,
    min_conf: float = 0.7,
) -> bool:
    """Would the cache serve question A's answer for question B?"""
    if row.sim < threshold:
        return False
    if use_entities and not row.entities_match:
        return False
    if ce_model is not None and row.ce_conf[ce_model] < min_conf:
        return False
    return True


def summarize(
    rows: list[Row], *, threshold: float, min_conf: float, ce_models: list[str]
) -> list[dict]:
    configs: list[tuple[str, dict]] = [
        ("similarity only (plain semantic cache)", {"use_entities": False}),
        ("+ entity guard", {"use_entities": True}),
    ]
    configs += [(f"+ entity guard + {m}", {"use_entities": True, "ce_model": m}) for m in ce_models]

    out = []
    for name, kw in configs:
        res: dict = {"config": name}
        for group in ("entity", "intent", "safe"):
            g = [r for r in rows if r.group == group]
            hits = sum(is_hit(r, threshold=threshold, min_conf=min_conf, **kw) for r in g)
            res[group] = (hits, len(g))
        out.append(res)
    return out


def render_markdown(summary: list[dict], *, threshold: float, min_conf: float) -> str:
    n_entity = summary[0]["entity"][1]
    n_intent = summary[0]["intent"][1]
    n_safe = summary[0]["safe"][1]
    lines = [
        "# Benchmark results",
        "",
        f"Similarity threshold {threshold}, revalidation threshold {min_conf}. "
        f"{n_entity} entity traps, {n_intent} intent traps, {n_safe} safe paraphrases (hand-written, FR/EN).",
        "",
        "False positives = trap pairs wrongly served from cache (lower is better). "
        "Hits kept = safe paraphrases correctly served (higher is better).",
        "",
        f"| Configuration | False positives, entity traps (/{n_entity}) | False positives, intent traps (/{n_intent}) "
        f"| Safe hits kept (/{n_safe}) |",
        "|---|---|---|---|",
    ]
    for r in summary:
        lines.append(f"| {r['config']} | {r['entity'][0]} | {r['intent'][0]} | {r['safe'][0]} |")
    lines += [
        "",
        "With zero observed failures out of n pairs, the 95% upper bound on the true failure rate "
        f"is roughly 3/n (about {3 / n_entity:.0%} for {n_entity} pairs). A small hand-written set cannot show more.",
        "",
    ]
    return "\n".join(lines)
