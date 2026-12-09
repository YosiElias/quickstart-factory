# Output template — `implementation-manifest.yaml`

**Written by:** implementation verifier, accepted by the main agent, Phase 7
**Path:** `.qs-factory/pipeline/implementation-manifest.yaml`
**Consumed by:** `rh-qs-deploy`, `rh-qs-debug-and-deploy`, `rh-qs-test-suite`, `rh-qs-document`
**Contract:** [pipeline-contracts.md §3](../../../../docs/foundation/pipeline-contracts.md#3-implementation-manifestyaml)

A record of what was actually built, not what was planned. Every entry must correspond to a file on
disk — if the spec said a package would exist and it does not, that is a deviation, not a manifest
entry.

`packages` is keyed by real package name; the keys below are examples. Omit any sub-key that does
not apply (no `endpoints` for a worker, no `routes` for a backend).

```yaml
spec_version: 1
quickstart_name: "Example Quickstart"
slug: example-quickstart
skill: rh-qs-implement
created_at: "2026-10-20T00:00:00Z"

packages:
  api:
    endpoints:
      - method: POST
        path: /api/v1/items
        description: "Create an item"
        request_schema: CreateItemRequest
        response_schema: ItemResponse
      - method: GET
        path: /health
        description: "Liveness and readiness probe target"
        request_schema: null
        response_schema: HealthResponse
    services:
      - name: store_service
        file: packages/api/src/api/services/store.py
        description: "Vector store access"
    db_models:
      - name: Item
        file: packages/api/src/api/models/item.py
        table: items
        fields: [id, title, embedding, created_at]
    env_vars:
      - name: DATABASE_URL
        description: "Async PostgreSQL DSN"
        example: "postgresql+asyncpg://user:pass@pgvector:5432/app"

  ui:
    routes:
      - path: /
        component: ItemsDashboard
        description: "Primary analyst view"
    env_vars:
      - name: VITE_API_BASE_URL
        description: "Base URL of the API"
        example: "/api"

# Beyond the base contract — what downstream skills otherwise have to rediscover.

contracts:
  - id: api-http
    path: contracts/openapi.yaml
    content_hash: "sha256:…"
    owner: api
    provider_verification: passed
    consumer_verification: passed

helm:
  chart_path: chart/
  dependencies:
    - name: pgvector
      repository: <chart repo url>
      version: <resolved version>
      condition: pgvector.enabled
  inference_services: [<names rendered for delivery: rhoai components>]
  containerfiles:
    - package: api
      path: packages/api/Containerfile
  jobs: [<migration / seed job names>]
  runtime_inputs:
    - id: external-model-secret
      required: true
      applies_to: [external-endpoint]
      resource_ref: {kind: Secret, name: model-credentials, key: api-key}
      action: Create model-credentials with the api-key key in the target namespace.
  lint: pass
  template: pass

verification:
  tested_commit: <source commit verified in Phase 7>
  report: .qs-factory/pipeline/implementation-report.md
  integration:
    status: inapplicable
    reason: The required flow needs a live serving endpoint and has no local harness.

test_coverage:
  total_tests: 0
  by_package:
    api: 0
    ui: 0
  test_command: "make test"
  test_result: pass        # pass | fail — the real result, never aspirational

acceptance:
  total: 0
  passed: 0
  unverified: []           # criterion ids still unverified, with the reason
deviations: []             # copied from implementation-spec.yaml deviations[]

dependencies:
  - spec: .qs-factory/designs/architecture-spec.yaml
    fields_used: [components, technology_stack, integration_patterns, testing_strategy]
    content_hash: "sha256:…"
  - spec: .qs-factory/designs/architecture-diagram.mmd
    fields_used: [edges]
    content_hash: "sha256:…"
  - spec: .qs-factory/pipeline/implementation-spec.yaml
    fields_used: [contracts, components, acceptance_criteria]
    content_hash: "sha256:…"
```

## Rules

- Use `helm.runtime_inputs: []` when there are no inputs. See the pipeline contract for
  value paths, named resource references, and option applicability.
- Record the local integration result and evidence reference, or its inapplicability reason.

- `test_coverage.test_result` and `helm.lint` / `helm.template` record what actually happened. A
  failing run is reported as failing.
- `acceptance.unverified` must be empty for a clean finish. Non-empty means Phase 7 surfaced it to
  the user — it is not an error in the manifest, it is the honest record.
- The `content_hash` of `architecture-spec.yaml` is what downstream skills use to detect that the
  design moved after implementation. Use the hash of the pinned design input used for planning.
