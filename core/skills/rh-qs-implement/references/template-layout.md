# Monorepo layout and per-package conventions

The conventional shape of a quickstart repository. **Not a mandate** — the package layout is decided
per quickstart from the architecture spec's components and approved at the Phase 2 gate. A
three-component quickstart does not get an unused `packages/ingestion/`, and a quickstart with nine
agent tools may well have nine packages. What follows is the shape to depart from deliberately, not
the shape to fill in.

## Directory tree

```
<quickstart-slug>/
├── .qs-factory/             # factory bookkeeping (designs/, pipeline/) — not application code
├── contracts/               # frozen interfaces, written in Phase 3
├── packages/
│   ├── common/              # shared library + API.md — every package imports it, none modifies it
│   ├── configs/             # shared ruff, mypy, eslint, tsconfig, prettier
│   ├── api/                 # HTTP service (uv, pyproject.toml, Containerfile)
│   │   ├── src/
│   │   └── tests/
│   ├── ui/                  # React + Vite (pnpm, Containerfile)
│   │   └── src/
│   ├── db/                  # SQLAlchemy + Alembic
│   │   ├── src/db/
│   │   └── alembic/versions/
│   └── <component>/         # one per `delivery: application` component
├── chart/                   # the Helm chart — always `chart/`, never `deploy/helm/<slug>/`
├── Makefile
├── turbo.json               # Node workspaces only
├── pnpm-workspace.yaml      # Node workspaces only
├── pyproject.toml           # uv workspace root
├── .env.example             # names and descriptions only
├── .gitignore
├── CONVENTIONS.md
└── docs/images/             # diagrams for the README, authored later by rh-qs-document
```

There is **no `compose.yml`** and no local-runtime target. OpenShift is the only deploy target.
Tests, linters and type checkers run on the dev machine; the application itself does not.

## Package dependency shape

```
ui  ──HTTP (openapi.yaml)──►  api  ──import──►  db
tools / workers             ──►  api or the orchestration layer
ingestion (when present)    ──writes──►  db / vector store
every package               ──imports──►  common
```

Dependencies flow one way. A cycle between two application packages means the shared part belongs in
`common`.

## Per-package conventions

**Python service**

- Settings through the `common` settings base. Never read `os.environ` directly.
- Routes in `src/routes/`, registered in `main.py`; schemas in `src/schemas/`.
- Tests in `tests/` with `conftest.py` fixtures; depend on upstream packages' fakes, not live services.
- Ruff + strict mypy from `packages/configs/`.

**UI**

- File-based routes under `src/routes/`; API calls isolated in `src/services/`; server state in
  `src/hooks/` via TanStack Query.
- The API client is built on **types generated from `contracts/openapi.yaml`** and committed. Never
  hand-write a response type.
- `VITE_API_BASE_URL` for the API base URL — no hardcoded hosts.
- Vitest + Testing Library.

**Database**

- Models in `src/db/models.py`, matching `contracts/schema.sql`.
- Every model change is an Alembic revision. A test asserts the migration head matches the contract.
- Consumers import the public session/repository API, never a model's internals.

**Shared library (`packages/common`)**

- Everything public appears in `packages/common/API.md`. If it is not there, it is private.
- Built once by `foundation-builder`; immutable to every component subagent thereafter.

## Helm chart

Typical templates — write what the quickstart needs, nothing more:

```
chart/templates/
├── _helpers.tpl
├── <component>-deployment.yaml / -service.yaml
├── routes.yaml              # OpenShift Route
├── database-pvc.yaml
├── migration-job.yaml       # Helm post-install/post-upgrade hook
├── seed-job.yaml
├── inferenceservice.yaml    # delivery: rhoai components
├── servingruntime.yaml
├── secret.yaml
├── serviceaccount.yaml
└── network-policies.yaml
```

The template ships a placeholder `chart/templates/test-model-access.yaml`. Replace it with a real
Helm test or delete it.

Secrets are wired through `values.yaml` with **empty committed defaults** and supplied at install
time. No credential, token or password literal ever lands in the repository.

## ai-architecture-charts

Cluster-managed infrastructure comes from `https://rh-ai-quickstart.github.io/ai-architecture-charts`
as pinned Helm dependencies: `ogx-ai` (preferred over `llama-stack` for new work), `llm-service`,
`pgvector`, `minio`, `oracle-db`, `ingestion-pipeline`, `configure-pipeline`, `mcp-servers`,
`keycloak`.

Pick object storage from what the design specifies — there is no default. Pin every dependency to a
resolved version; `TBD`, `latest` and version ranges are all rejected by the spec validator.

## Rename checklist

The template ships placeholders. Every one must be substituted:

| Location | What to replace |
|---|---|
| `chart/Chart.yaml` | `my-quickstart` → slug; `CONTRIBUTOR_NAME` → the real maintainer |
| `chart/values.yaml` | image repositories, release names |
| `chart/templates/` | label values, resource name prefixes |
| `pyproject.toml` / `package.json` | package names if scoped |
| `Makefile` | image build tags, default namespace |
| `.env.example` | database name, service hostnames |

A grep for `my-quickstart`, `CONTRIBUTOR_NAME` and `ai-quickstart-template` must come back empty
before Phase 7.
