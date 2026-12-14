# Benchmark results

Similarity threshold 0.85, revalidation threshold 0.7. 31 entity traps, 12 intent traps, 19 safe paraphrases (hand-written, FR/EN).

False positives = trap pairs wrongly served from cache (lower is better). Hits kept = safe paraphrases correctly served (higher is better).

| Configuration | False positives, entity traps (/31) | False positives, intent traps (/12) | Safe hits kept (/19) |
|---|---|---|---|
| similarity only (plain semantic cache) | 25 | 5 | 8 |
| + entity guard | 0 | 5 | 8 |
| + entity guard + cross-encoder/ms-marco-MiniLM-L-6-v2 | 0 | 5 | 7 |
| + entity guard + cross-encoder/quora-distilroberta-base | 0 | 2 | 6 |

With zero observed failures out of n pairs, the 95% upper bound on the true failure rate is roughly 3/n (about 10% for 31 pairs). A small hand-written set cannot show more.
