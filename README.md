# CacheGuardian

**Semantic cache for LLMs that blocks false-positive hits using entity extraction and cross-encoder revalidation.**

Built with FastAPI, Redis, Qdrant and LiteLLM.

## How it works

<img width="1168" height="1623" alt="how-it-works" src="https://github.com/user-attachments/assets/280eb7ea-be52-48f0-b55e-e88ff72b0bf3" />

## Architecture

Hexagonal architecture: the domain logic depends only on ports (interfaces), so an adapter such as Redis or Qdrant can be replaced without changing it.

```
api/             HTTP layer (FastAPI)
caching/         cache policy, entity guard, Redis and Qdrant adapters
revalidation/    cross-encoder revalidation
llm_gateway/     LiteLLM adapter
scripts/         end-to-end check
tests/           unit tests and benchmark
main.py          composition root
```

## Results

### End-to-end demo (Docker Compose, Groq, clean cache)
| Question | Result |
|---|---|
| Original question (2023) | miss, LLM call (~4.7 s), answer stored |
| Same question again | exact hit, ~1 ms |
| Paraphrase, same year | semantic hit, similarity 0.84, revalidation 0.997, ~126 ms, no LLM call |
| Same wording, year 2024 | miss: the entity guard refused the 2023 answer |

The embedding model rated the 2023 and 2024 questions 0.988 similar, and the
cross-encoder scored them 1.000. Neither model sees the year change; the entity
guard is what blocks it.

### Benchmark (62 hand-written FR/EN pairs, similarity threshold 0.85)
| Configuration | False positives, entity traps (/31) | False positives, intent traps (/12) | Safe hits kept (/19) |
|---|---|---|---|
| Similarity only (plain semantic cache) | 25 | 5 | 8 |
| + entity guard | 0 | 5 | 8 |
| + guard + cross-encoder ms-marco-MiniLM-L-6-v2 | 0 | 5 | 7 |
| + guard + cross-encoder quora-distilroberta-base | 0 | 2 | 6 |

The entity guard removes all false positives on entity traps (dates, amounts, IDs).
Intent traps without entities (cancel vs renew, enable vs disable) still leak:
5 of 12 with the default cross-encoder, 2 of 12 with a paraphrase-trained one.
Zero observed failures on 31 pairs only bounds the true rate at roughly 10% (95%).

## Configuration notes
- `SIMILARITY_THRESHOLD` is 0.80 in the demo: the MiniLM embedder is English-oriented,
  and a French paraphrase scored 0.84 against the default 0.85. The entity guard and
  the cross-encoder sit behind it, so a looser embedding threshold is acceptable.
- `LLM_DEFAULT_MODEL` must be a model your Groq key can access (e.g. `groq/openai/gpt-oss-20b`).
- Run `scripts/e2e_check.py` once per clean start (`docker compose down -v`, then `up`).
  Redis keeps answers for 24 h, so a second run shows exact hits and the last check reports FAIL.

## Known limitations
- The benchmark is small and hand-written; it shows behavior, not a statistical rate.
- Entity guard numbers are partly fitted to the dataset (it was extended after the first run exposed gaps).
- Intent traps without entities are only partly caught (see results above).
- The ms-marco cross-encoder is trained for search relevance and adds little protection here.
- A looser similarity threshold increases candidates; protection relies on the guard and cross-encoder.
- Single default tenant, no authentication, in-memory stats.
