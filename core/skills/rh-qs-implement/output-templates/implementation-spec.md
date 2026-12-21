# Output template — `implementation-spec.yaml`

**Written by:** implementation planner, Phase 2
**Field semantics:** [../spec-template.md](../spec-template.md)

Write the draft to the assigned run path. The published spec goes to
`.qs-factory/pipeline/implementation-spec.yaml`.

The example below uses a three-component quickstart (a UI, an API, and an upstream vector-store
chart) to keep it readable. **Component names, counts and package paths are examples only** — derive
yours from `architecture-spec.yaml`.

```yaml
spec_version: 1
quickstart_name: "Example Quickstart"
slug: example-quickstart
skill: rh-qs-implement
created_at: "2026-10-20T00:00:00Z"

inputs:
  - path: .qs-factory/designs/architecture-spec.yaml
    content_hash: "sha256:1f0c…"
  - path: .qs-factory/designs/architecture-diagram.mmd
    content_hash: "sha256:9ab3…"

scope:
  in_scope:
    - "Application packages under packages/ for every delivery: application component"
    - "Interface contracts under contracts/"
    - "Unit and contract tests for every package"
    - "The entire Helm chart: dependencies, values, templates, InferenceServices, Containerfiles"
  out_of_scope:
    - ".github/workflows/** — owned by rh-qs-test-suite"
    - "README.md and docs/** — owned by rh-qs-document"
    - "Any oc or kubectl invocation — forbidden; use Helm/Makefile targets per rh-qs-secure"
    - "Cluster deployment and verification — owned by rh-qs-debug-and-deploy"
    - "compose.yml or any local runtime — technology_stack.local_runtime says not required"
  open_questions:
    - id: oq-1
      question: "Which embedding dimension does the vector store use?"
      blocking: true
      resolved_as: "1536 — confirmed by the user on 2026-10-20"

journeys:
  - id: find-items
    source: "PRD § Search the catalog"
    inputs: ["Catalog contains a matching item and an unrelated item", "Search for red bicycle"]
    steps:
      - "Frontend sends the user's search text through api-http GET /api/v1/items."
      - "Backend queries the catalog via store-schema using that text and returns matching items."
      - "Frontend renders the names returned by api-http."
    outcome: "The analyst sees the red bicycle and no unrelated item without supplying an item ID."
    criteria: [backend-ac-3, frontend-ac-2]

conventions:
  python: |
    Async everywhere below the route layer. No sync DB calls.
    Settings come from packages/common BaseSettings; never read os.environ directly.
    Public functions are fully type-annotated; no Any in a signature.
  typescript: |
    No any. API types are generated only — never hand-written.
    Data fetching goes through TanStack Query hooks, never inside a component body.
  errors: |
    Raise the error types from packages/common.errors. Never raise bare Exception.
    Every HTTP error response uses the error envelope in contracts/errors.md.
  config: |
    Every configurable value is an env var declared in the work unit's env_vars.
  secrets: |
    No secret literals. Secrets arrive as env vars sourced from a Kubernetes Secret.
  forbidden_strings:
    - "ai-quickstart-template"
    - "my-quickstart"
    - "CONTRIBUTOR_NAME"
    - "localhost"
    - "TODO"

contracts:
  - id: api-http
    kind: openapi
    path: contracts/openapi.yaml
    content_hash: "sha256:…"
    owner: backend
    consumers: [frontend]
    guarantees:
      side_effects: "GET endpoints are side-effect free. POST /items is idempotent on client_token."
      errors: "400 VALIDATION_ERROR, 404 NOT_FOUND, 503 UPSTREAM_UNAVAILABLE — envelope per contracts/errors.md"
      timeouts_retries: "Server responds within 30s. Clients retry 503 twice with exponential backoff; never retry 4xx."
      ordering: "none"
      versioning: "Path-prefixed /api/v1. A breaking change requires a new prefix."
    verification:
      provider: "uv run pytest packages/api/tests/test_openapi_contract.py"
      consumer: "Generate UI types in scratch space and compare"
    change_policy: "owner-only; a consumer needing a change returns to the main agent"

  - id: store-schema
    kind: sql-ddl
    path: contracts/schema.sql
    content_hash: "sha256:…"
    owner: backend
    consumers: [vector-store]
    guarantees:
      side_effects: "DDL only. Applied by the migration Job, never at request time."
      errors: "n/a"
      timeouts_retries: "n/a"
      ordering: "Migrations apply in revision order; the head must match this file."
      versioning: "Alembic revision chain."
    verification:
      provider: "uv run pytest packages/api/tests/test_schema_parity.py"
      consumer: "Render the migration job and check how it loads the schema"
    change_policy: "owner-only"

build_order:
  units: [backend, frontend]
  cycle_breaks:
    - cycle: [service-a, service-b]
      edge_removed: "service-b -> service-a"
      diagram_edge_used: "ServiceA -->|HTTP| ServiceB"
      rationale: >
        architecture-spec.yaml declares the dependency on both sides. The diagram shows A calling B,
        so B does not depend on A. The diagram's edge direction wins.

components:
  backend:
    work_unit_id: backend
    delivery: application
    type: backend
    package_path: packages/api
    role: "HTTP API serving the UI and querying the vector store"

    depends_on: [vector-store]
    owns_contracts: [api-http, store-schema]
    consumes_contracts: []

    files_to_create:
      - path: packages/api/pyproject.toml
        purpose: "uv workspace member, dependencies, tool config inherited from packages/configs"
      - path: packages/api/src/api/main.py
        purpose: "FastAPI app factory, router registration, lifespan"
      - path: packages/api/src/api/routes/items.py
        purpose: "Routes implementing the /api/v1/items paths in contracts/openapi.yaml"
      - path: packages/api/src/api/fake.py
        purpose: "In-memory fake satisfying the same Protocol, for downstream consumers"
      - path: packages/api/tests/test_openapi_contract.py
        purpose: "Asserts the generated OpenAPI matches contracts/openapi.yaml exactly"
      - path: packages/api/tests/test_search.py
        purpose: "Exercise item search against a seeded catalog"
    files_to_modify: []

    env_vars:
      - name: DATABASE_URL
        description: "Async PostgreSQL DSN for the vector store"
        example: "postgresql+asyncpg://user:pass@pgvector:5432/app"

    references:
      - kb_file: components/fastapi-backend.md
        pinned_approach: "Async SQLAlchemy 2 sessions via a lifespan-managed engine"
        source_repo: "https://github.com/rh-ai-quickstart/<repo>"
        source_ref: "a1b2c3d"
        match_reason: "Same stack and same async session lifecycle question"
        adopt: ["Lifespan engine creation", "Dependency-injected session"]
        reject: ["Module-level global engine — breaks test isolation"]
        gotchas: ["asyncpg rejects the postgresql:// scheme; it must be postgresql+asyncpg://"]

    implementation_freedom:
      - "Internal module layout under src/api/"
      - "Service-layer decomposition"
      - "Test fixture design"
    constraints:
      - "Route paths, methods, status codes and schemas come from contracts/openapi.yaml verbatim"
      - "No business logic in route handlers"

    acceptance_criteria:
      - id: backend-ac-1
        statement: "When the API receives a request, the served OpenAPI document shall be byte-identical in shape to contracts/openapi.yaml."
        verify:
          approach: "Compare served OpenAPI with the frozen file"
          expect: "exit 0"
        evidence_required: "pytest summary line showing the contract test passed"
        status: unverified
      - id: backend-ac-2
        statement: "If the vector store is unreachable, then the API shall return 503 with code UPSTREAM_UNAVAILABLE."
        verify:
          approach: "Exercise the failure path with an unavailable store"
          expect: "exit 0"
        evidence_required: "pytest output for the named test"
        status: unverified

      - id: backend-ac-3
        statement: "When queried by search text alone, GET /api/v1/items shall return only matching catalog items."
        verify:
          approach: "Query a seeded catalog by text through the API and compare the returned items"
          expect: "Only the matching item is returned"
        evidence_required: "pytest output for the catalog search"
        status: unverified

  frontend:
    work_unit_id: frontend
    delivery: application
    type: ui
    package_path: packages/ui
    role: "Browser UI for the analyst workflow"
    depends_on: [backend]
    owns_contracts: []
    consumes_contracts: [api-http]
    files_to_create:
      - path: packages/ui/src/api/types.ts
        purpose: "GENERATED from contracts/openapi.yaml — never hand-edited"
      - path: packages/ui/src/Search.tsx
        purpose: "Search form and matching item list"
      - path: packages/ui/tests/search.test.tsx
        purpose: "Submit a search through the form and check the displayed names"
    files_to_modify: []
    env_vars:
      - name: VITE_API_BASE_URL
        description: "Base URL of the API"
        example: "/api"
    references: []
    implementation_freedom: ["Component decomposition", "Styling approach within the house system"]
    constraints: ["All API types are generated; hand-written request/response interfaces are forbidden"]
    acceptance_criteria:
      - id: frontend-ac-1
        statement: "When types are regenerated from the contract, the committed types shall be unchanged."
        verify:
          approach: "Generate UI types in scratch space and compare"
          expect: "exit 0"
        evidence_required: "successful generated-file comparison"
        status: unverified

      - id: frontend-ac-2
        statement: "When the analyst submits search text, the UI shall show the matching item names from the API."
        verify:
          approach: "Submit red bicycle and check the request text and rendered names against the API fixture"
          expect: "The matching item appears"
        evidence_required: "UI test output for the search form"
        status: unverified

  vector-store:
    work_unit_id: vector-store
    delivery: chart
    type: database
    package_path: chart/
    role: "PostgreSQL with pgvector, delivered by an upstream chart"
    depends_on: []
    owns_contracts: []
    consumes_contracts: [store-schema]
    files_to_create: []
    files_to_modify:
      - path: chart/Chart.yaml
        changes: "Add the pgvector dependency pinned to a resolved version"
      - path: chart/values.yaml
        changes: "Add the pgvector values block and its enablement flag"
    env_vars: []
    references: []
    implementation_freedom: []
    constraints: ["Chart version must be a resolved version, never a range or 'TBD'"]
    acceptance_criteria:
      - id: vector-store-ac-1
        statement: "When the chart is templated, the pgvector subchart shall render without error."
        verify:
          approach: "Render the chart through the project Helm target"
          expect: "exit 0"
        evidence_required: "helm template exit status and absence of stderr"
        status: unverified

acceptance_criteria:
  - id: global-ac-1
    statement: "When the repository is linted, all configured linters shall pass."
    verify: {approach: "make lint", expect: "exit 0"}
    evidence_required: "full make lint output"
    status: unverified
  - id: global-ac-2
    statement: "When the test suite runs, all tests shall pass."
    verify: {approach: "make test", expect: "exit 0"}
    evidence_required: "test summary showing counts and zero failures"
    status: unverified
  - id: global-ac-3
    statement: "When the chart is linted and templated, both shall succeed."
    verify: {approach: "make helm-lint and make helm-template", expect: "exit 0"}
    evidence_required: "helm lint summary and helm template exit status"
    status: unverified

human_review:
  summary: >
    Three components. Two application packages — an async FastAPI backend owning the HTTP and SQL
    contracts, and a React UI consuming generated types. The vector store is delivered by the
    upstream pgvector chart, so it contributes chart wiring but no application code.
  decisions_requiring_approval:
    - decision: "Package layout: packages/api, packages/ui, packages/common, packages/configs"
      rationale: "Two application components plus the shared library and shared lint config"
      reversible: false
    - decision: "Pinned KB approach for the backend: lifespan-managed async engine"
      rationale: "The KB file offers three session strategies; the other two break test isolation"
      reversible: true
    - decision: "Cycle break: dropped service-b -> service-a"
      rationale: "The diagram shows A calling B; the spec declared the dependency on both sides"
      reversible: false
  deferred:
    - "CI workflows — rh-qs-test-suite"
    - "README and architecture images — rh-qs-document"

validation_rules: <see ../spec-template.md#validation-rules>

deviations: []

dependencies:
  - spec: .qs-factory/designs/architecture-spec.yaml
    fields_used: [components, technology_stack, integration_patterns, testing_strategy]
    content_hash: "sha256:1f0c…"
  - spec: .qs-factory/designs/architecture-diagram.mmd
    fields_used: [edges]
    content_hash: "sha256:9ab3…"
```
