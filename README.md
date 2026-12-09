# Idea Generator with Go / No-Go

Multi-agent system that discovers project ideas and returns GO / PIVOT / NO-GO / INSUFFICIENT_EVIDENCE
with evidence. See the course description and guide for the full spec (modules M1-M14).

## Status
| Module | State |
|---|---|
| M11 Verdict Engine (`services/verdict`) | done: gates, weights, confidence, sensitivity, challenge, what-if. 37 tests |
| M2 Profile, Session, Cache (`services/store`) | done: Postgres schema + migrations, layered API, Redis cache. 42 tests on real Postgres/Redis |
| M5 Tool Layer (`services/tools`) | done: allow-list, robots, rate limit, sanitiser, 3 connectors, run budget. 115 tests (HTTP mocked) |
| Platform | manifests for M2/M5/M11 + Postgres + Redis + NetworkPolicy; PR workflow; **not yet run on a cluster or on GitHub** |
| M1/M3/M6/M7/M8/M9/M10/M12/M13/M14 | implemented as deployable services with a working web UI, stateful orchestrator, seeded KB, model interface, tracing/replay and delivery manifests |

## Run locally
    cp .env.example .env
    docker compose up --build

Open the web UI at http://localhost:8000.
Service ports are: store :8002, tools :8005, verdict :8004, orchestrator :8001,
knowledge base :8003, niches :8006, ideation :8007, scorer :8008,
model server :8009, critic :8010 and AgenticOps :8011.

Tests (`store` needs Postgres and Redis; URLs are in `services/store/tests/conftest.py`):

    cd services/verdict && VERDICT_CONFIG=../../config/verdict.json python -m pytest -q
    cd services/tools   && python -m pytest -q
    cd services/store   && python -m pytest -q

## Deploy to Kubernetes (kind/minikube/k3d with a CNI that enforces NetworkPolicy, e.g. Calico)
    kubectl apply -f k8s/namespace.yaml
    kubectl create secret generic idea-secrets -n idea-validator \
      --from-literal=POSTGRES_PASSWORD=... --from-literal=DATABASE_URL=postgresql://idea:...@postgres:5432/idea_validator \
      --from-literal=GITHUB_TOKEN= --from-literal=REDDIT_TOKEN=
    kubectl create configmap verdict-config -n idea-validator --from-file=verdict.json=config/verdict.json
    kubectl create configmap tools-config   -n idea-validator --from-file=tools.json=config/tools.json
    # build, tag by commit SHA, push/load each image, put the tag in k8s/*.yaml, then:
    kubectl apply -f k8s/postgres.yaml -f k8s/redis.yaml
    kubectl apply -f k8s/store.yaml -f k8s/tools.yaml -f k8s/verdict.yaml
    kubectl apply -f k8s/networkpolicy.yaml
    ./scripts/test_networkpolicy.sh        # screenshot this: non-M5 pod blocked, M5 pod allowed
    kubectl rollout undo deploy/store -n idea-validator   # rollback demo

## Key behaviours
- **M2** `PUT /users/{id}/profile` bumps `version` only on a real change. Cache keys contain idea, profile, rubric and config
  versions, and every lookup returns an `X-Cache: HIT|MISS` header; `/cache/stats` and `/metrics` expose hit rates.
- **M5** `POST /fetch {"connector":"hackernews","params":{"item":123},"run_id":"run_1"}`. Fetched text is sanitised
  before anyone sees it (cache included); `/metrics` counts blocked injections for the dashboard.
- Add a source domain in `config/tools.json` (set `"api": false` to enforce robots.txt). Read the site's terms first.

## Rules
Protected `main`, PRs only, one review from the other member. Conventional commits. Never commit keys.
Keep `docs/ai-usage-log.md` up to date; decision records are in `docs/decisions/`.
