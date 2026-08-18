# Semantic Gateway

Cache sémantique pour LLM avec protection structurelle contre les faux positifs de similarité.

## Le problème

Les caches sémantiques existants (GPTCache, Redis+LangChain) réduisent les coûts d'API LLM en réutilisant les réponses à des questions similaires. Mais ils partagent une faille documentée et non résolue par les outils accessibles aujourd'hui : un score de similarité élevé ne garantit pas que deux questions ont le même sens exact.

*"Quel est le tarif ?"* posé à un an d'écart peut sembler identique à un moteur de similarité — et pourtant renvoyer une réponse obsolète, avec la même confiance qu'une bonne réponse. Dans un service client, un ERP, ou tout système d'entreprise, cette erreur silencieuse coûte cher et abîme la confiance.

## La solution

Un cache sémantique qui refuse de faire confiance au score de similarité seul. Avant de servir une réponse en cache, deux niveaux de validation :

1. **Extraction d'entités critiques** (`caching/application/entity_guard.py`) — dates, montants, périodes relatives, identifiants. Si elles diffèrent entre la question posée et le candidat en cache, rejet automatique, peu importe le score de similarité.
2. **Revalidation par cross-encoder** (`revalidation/`) — un second modèle confirme que l'intention réelle correspond avant de valider le hit.

Un benchmark chiffré (`tests/benchmark/test_false_positive_rate.py`) prouve ce comportement sur un jeu de paires de questions volontairement pièges.

## Architecture

Hexagonale, en modules autonomes, chacun structuré en `entities/` (objets métier purs) / `application/` (logique + ports) / `infrastructure/` (adapters concrets). Le domaine ne dépend d'aucune techno externe — Qdrant, Redis, le LLM et le cross-encoder sont interchangeables via des interfaces (ports).

Détails complets : voir [`ARCHITECTURE.md`](./ARCHITECTURE.md).

```
caching/          # cache exact-match + sémantique + garde-fou d'entités
revalidation/      # confirmation cross-encoder avant de servir un hit
llm_gateway/        # multi-LLM via LiteLLM (Groq, OpenAI, Anthropic, +100 autres)
security/            # auth par clé API, isolation multi-tenant, validation d'input
observability/        # logs structurés JSON + traceId, circuit breaker, métriques Prometheus
api/                    # endpoints REST (FastAPI) + middlewares
cli/                     # terminal de démo
tooling/generator/        # génère la structure d'un nouveau module
```

## Ce qui fonctionne aujourd'hui (honnêtement)

- ✅ Extraction d'entités critiques (`entity_guard.py`) — **16/16 tests unitaires passent**
- ✅ Politique de cache (exact-match → sémantique → garde-fou → décision) — **7/7 tests passent**, avec mocks (pas de dépendance externe requise)
- ✅ Benchmark anti-faux-positifs — **0% de faux positifs** sur 5 paires pièges, **0% de sur-rejet** sur 3 paires sûres
- ✅ Générateur de module (`tooling/generator/`) — testé, génère une structure hexagonale valide
- ✅ Adapters Qdrant, Redis, LiteLLM, cross-encoder — codés avec gestion d'erreurs, retry, timeout ; **tests d'intégration présents mais nécessitent une instance réelle** (`docker-compose up`) pour être exécutés
- ✅ API REST (`/ask`, `/stats`, `/cache/{id}`, `/health`, `/metrics`) — assemblée, non encore testée en charge

## Ce qui n'est PAS encore fait

- Tests de charge / performance réelle
- Isolation multi-tenant testée en conditions réelles (la logique existe, pas encore éprouvée)
- Dashboard (hors scope volontairement — voir `ARCHITECTURE.md`)
- Support de bases vectorielles alternatives (pgvector) — en roadmap
- Mode air-gapped pour environnements sensibles — en roadmap
- SDK client dédié — en roadmap

## Installation

```bash
git clone <repo-url>
cd semantic-gateway
cp .env.example .env
# éditer .env avec vos clés API LLM

docker-compose up
```

L'API est disponible sur `http://localhost:8000`. Documentation interactive : `http://localhost:8000/docs`.

## Développement local

```bash
pip install -r requirements-dev.txt
export PYTHONPATH=.

# Tests unitaires (rapides, sans dépendances externes)
pytest tests/unit -v

# Benchmark anti-faux-positifs
pytest tests/benchmark -v -s

# Tests d'intégration (nécessitent docker-compose up qdrant redis)
pytest tests/integration -v

# Lint
ruff check .
black --check .
```

## Générer un nouveau module

```bash
python -m tooling.generator.generate_module --name mon_module \
  --entity mon_entite --port mon_port --service mon_service --adapter mon_adapter
```

## Utilisation (exemple)

```bash
curl -X POST http://localhost:8000/ask \
  -H "X-API-Key: demo-key-change-me" \
  -H "Content-Type: application/json" \
  -d '{"question": "Quel est le tarif en 2023 ?"}'
```

## Roadmap

- [ ] Tests de charge (locust/k6)
- [ ] Support pgvector comme alternative à Qdrant
- [ ] SDK client Python
- [ ] Mode air-gapped
- [ ] Application du même moteur à d'autres cas d'usage (déduplication de tickets support, bases de connaissances internes)

## Licence

MIT
