# Idea Generator with Go / No-Go

Multi-agent system that discovers project ideas and returns GO / PIVOT / NO-GO / INSUFFICIENT_EVIDENCE
with evidence. See the course description and guide for the full spec (modules M1-M14).

## Status
| Module | State |
|---|---|
| M11 Verdict Engine (`services/verdict`) | done: gates, weights, confidence, sensitivity, challenge, what-if. 37 tests |
| M2 Profile, Session, Cache (`services/store`) | done: Postgres schema + migrations, layered API, Redis cache. 42 tests on real Postgres/Redis |
| M5 Tool Layer (`services/tools`) | done: allow-list, robots, rate limit, sanitiser, 3 connectors, run budget. 115 tests (HTTP mocked) |
| Platform | Public images are published to Docker Hub; main requires PR review and CI; Kubernetes deployment still requires a reachable cluster and secrets |
| M1/M3/M6/M7/M8/M9/M10/M12/M13/M14 | service prototypes are present; the KB's 1,500 starter cards are synthetic examples, not collected source data; M10 is a deterministic fallback, not a trained model |

## Run locally
    cp .env.example .env
    docker compose up --build

Open the web UI at http://localhost:8000.
The workspace includes profile setup, idea capture and versioning, run-status
tracking, searchable idea history, and side-by-side comparison of saved verdicts.
Service ports are: store :8002, tools :8005, verdict :8004, orchestrator :8001,
knowledge base :8003, niches :8006, ideation :8007, scorer :8008,
model server :8009, critic :8010 and AgenticOps :8011.
Public image tags for the initial source snapshot use `1998e8d`, for example
`123ah/idea-generator-gateway:1998e8d`.

Tests (`store` needs Postgres and Redis; URLs are in `services/store/tests/conftest.py`):

    cd services/verdict && VERDICT_CONFIG=../../config/verdict.json python -m pytest -q
    cd services/tools   && python -m pytest -q
    cd services/store   && python -m pytest -q

## Jenkins CI/CD
Run this `Jenkinsfile` from a multibranch Pipeline job with the Pipeline, GitHub
Branch Source, and Credentials Binding plugins enabled; configure a GitHub webhook
for push and pull-request events. The configured Windows agent needs Git for Windows
(with Bash at `C:\Program Files\Git\bin\bash.exe`), Docker Desktop with the Compose
plugin, and `kubectl`. Python checks run in a Python 3.12 container, and Docker must
be able to reach local Compose services through `host.docker.internal`. For
production, use a dedicated agent rather than building on the Jenkins controller.
Service checks run sequentially to limit memory use on smaller agents.
Configure these Jenkins credentials:

- `github-api-token`: GitHub username/password credential used by Branch Source.
  The token needs repository contents and pull requests read access, plus commit
  statuses read/write access so Jenkins can report build results to GitHub.
- `dockerhub`: Docker Hub username and access token for publishing images.
- `idea-validator-kubeconfig`: a secret-file credential containing the deployment kubeconfig.

The pipeline runs lint, type checks, and tests for all services on branches and pull
requests. Only `main` publishes commit-tagged images and deploys; daily scheduled
builds run the evaluation job without republishing or redeploying. Ensure the Jenkins
service account can deploy to the `idea-validator` namespace and the cluster already
has the `idea-secrets` Secret. A missing credential, secret, or reachable cluster
fails the corresponding stage explicitly.
Test dependencies are cached in the Docker volume `idea-generator-pip-cache`, which
persists across CI runs on that Docker host; service checks remain sequential to
limit memory use.

## Deploy to Kubernetes (kind/minikube/k3d with a CNI that enforces NetworkPolicy, e.g. Calico)
    kubectl apply -f k8s/namespace.yaml
    kubectl create secret generic idea-secrets -n idea-validator \
      --from-literal=POSTGRES_PASSWORD=... --from-literal=DATABASE_URL=postgresql://idea:...@postgres:5432/idea_validator \
      --from-literal=GITHUB_TOKEN= --from-literal=REDDIT_TOKEN=
    $env:REGISTRY="docker.io/123ah"; ./scripts/deploy.sh 1998e8d
    ./scripts/test_networkpolicy.sh        # screenshot this: non-M5 pod blocked, M5 pod allowed
    kubectl rollout undo deploy/store -n idea-validator   # rollback demo

Use a unique strong database password and matching `DATABASE_URL`; never use the
example values in [docs/secrets.example.yaml](docs/secrets.example.yaml) for a shared cluster.
The deployment script creates the ConfigMaps and applies the manifests. For future
releases, build and push the matching image tags with `REGISTRY=docker.io/123ah
./scripts/push_images.sh <commit-sha>`, then pass that exact tag to `deploy.sh`.

## Key behaviours
- **M2** `PUT /users/{id}/profile` bumps `version` only on a real change. Cache keys contain idea, profile, rubric and config
  versions, and every lookup returns an `X-Cache: HIT|MISS` header; `/cache/stats` and `/metrics` expose hit rates.
- **M5** `POST /fetch {"connector":"hackernews","params":{"item":123},"run_id":"run_1"}`. Fetched text is sanitised
  before anyone sees it (cache included); `/metrics` counts blocked injections for the dashboard.
- Add a source domain in `config/tools.json` (set `"api": false` to enforce robots.txt). Read the site's terms first.

## Rules
Protected `main`, PRs only, one review from the other member. Conventional commits. Never commit keys.
Keep `docs/ai-usage-log.md` up to date; decision records are in `docs/decisions/`.
