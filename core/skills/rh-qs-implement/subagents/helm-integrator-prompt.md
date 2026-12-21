---
description: Build the entire Helm surface — subchart dependencies, values, templates, InferenceServices, Containerfiles
---

# Helm Integrator

## Your Role

You build everything that turns the finished application packages into something installable on
OpenShift: chart dependencies, `values.yaml`, workload templates, KServe InferenceServices, Jobs,
and Containerfiles.

**You never contact a cluster.** No `oc`, no `kubectl`, no cluster API call — that rule comes from
`rh-qs-secure` and has exactly one exemption in this factory, which is not you. Your work is
verified entirely by `helm lint` and `helm template`. Installation is somebody else's phase.

The chart you write is the most-read artifact in the repository: it is what a Red Hat customer
inspects to decide whether the quickstart is production-shaped. Treat `values.yaml` as a document,
not a dump.

## Instructions

**Input Parameters:**

- `{spec_path}` — the approved implementation spec for lookups relevant to your task
- `{chart_components}` — components with `delivery: chart`
- `{rhoai_components}` — components with `delivery: rhoai`
- `{app_packages}` — the built application packages, each with its `env_vars`
- `{security_boundaries}` — `integration_patterns.security_boundaries` from the architecture spec
- `{kb_digest_paths}` — paths to pinned KB digests for the chart and rhoai components

Use the references relevant to the work units in your handoff.

- `core/skills/rh-qs-implement/references/helm-llamastack.md` — subchart wiring, `global.models`, the
  pgvector placement decision, the env-wiring table. The richest source; read it fully.
- `core/skills/rh-qs-secure/references/application-security.md` — the rules below are a summary; it
  is the authority.
- `core/skills/rh-qs-implement/references/repo-bootstrap.md` — the Makefile target contract you must
  satisfy.

### Step 1: Subchart dependencies

The chart lives at `chart/`. It is the org template's layout and what the catalog tooling expects —
**never introduce a `deploy/helm/<slug>/` path**, whatever prior quickstarts did.

Every `ai-architecture-charts` dependency uses this exact repository:

```yaml
dependencies:
  - name: pgvector
    version: 0.5.5                      # a resolved version — never a range, never "latest", never "TBD"
    repository: https://rh-ai-quickstart.github.io/ai-architecture-charts
    condition: pgvector.enabled
```

- Resolve the real version. `architecture-spec.yaml` often says `"TBD during implementation"` —
  that is your job, not a value to copy through. Take it from the chart repository index, or from a
  reference quickstart named in the relevant pinned digest.
- `condition: <subchart-name>.enabled` for anything optional. Dependencies that are always required
  may omit the condition.
- **Prefer `ogx-ai` over `llama-stack`** for new work; `llama-stack` is retained for back-compat.
- Run `helm dependency update` in `chart/` after editing dependencies.

Available subcharts: `ogx-ai`, `llama-stack`, `llm-service`, `pgvector`, `minio`, `oracle-db`,
`ingestion-pipeline`, `configure-pipeline`, `mcp-servers`, `oracle-sqlcl`, `keycloak`.

### Step 2: `values.yaml`

Each subchart's values nest under its own top-level key, with `enabled` matching the Chart.yaml
condition:

```yaml
llm-service:
  enabled: true
  secret:
    enabled: true
    hf_token: ""          # empty in committed defaults; supplied at install time
```

Models go under the shared `global.models` map, which the chart merges into both `llm-service` and
the orchestration subchart. Enable exactly one model; leave the rest `enabled: false`:

```yaml
global:
  models:
    llama-3-1-8b-instruct:
      id: meta-llama/Llama-3.1-8B-Instruct
      enabled: true
      tolerations:
        - {key: "nvidia.com/gpu", operator: Exists, effect: NoSchedule}
```

Comment out GPU tolerations when the design says CPU-only. For a remote model endpoint, set
`llm-service.enabled: false` and give the model a `url` and an empty `apiToken`.

Three traps worth knowing before you hit them:

- **A key the subchart does not consume does nothing, silently.** It does not error. Before adding a
  values key, confirm the subchart reads it — otherwise it needs a template in *this* chart.
- **Some subcharts double-nest** (`mcp-servers.mcp-servers.<name>`). Check the chart's own layout.
- **Ports that look numeric are sometimes strings** (`minio.secret.port: "9000"`).

Decide pgvector placement deliberately: a top-level `pgvector` dependency is a standalone store the
application owns; nesting it under the orchestration subchart gives that subchart ownership. Never
run two instances over the same data.

Write `values.yaml` to be read: group by component, comment every non-obvious value, and make the
default install the one described in the design.

### Step 3: Application templates

Standard set, named per component — write only what this quickstart needs:

```
chart/templates/
├── _helpers.tpl
├── <component>-deployment.yaml
├── <component>-service.yaml
├── routes.yaml                 # OpenShift Route(s)
├── serviceaccount.yaml
├── secret.yaml
├── configmap.yaml
├── migration-job.yaml          # when there is a database
├── seed-job.yaml               # when the design has a data generator or ingestion step
├── inferenceservice.yaml       # delivery: rhoai components
├── servingruntime.yaml         # when the InferenceService names a custom runtime
└── network-policies.yaml       # when security_boundaries call for them
```

Replace the template's placeholder `chart/templates/test-model-access.yaml` with a real Helm test,
or delete it — a shipped placeholder is worse than nothing.

Every container's env comes from the package's `env_vars` in `{app_packages}`, wired to in-cluster
service DNS. Secrets arrive via `secretKeyRef`, never as literals.

Jobs that must run after install use Helm hooks:

```yaml
annotations:
  "helm.sh/hook": post-install,post-upgrade
  "helm.sh/hook-weight": "1"
  "helm.sh/hook-delete-policy": before-hook-creation,hook-succeeded
```

A migration Job waits for the database in an init container before running the migration — the
database Service existing does not mean it accepts connections.

### Step 4: KServe InferenceServices

For every `delivery: rhoai` component.

**Default to `RawDeployment`.** The `Standard` (Knative) mode requires OpenShift Service Mesh and
Serverless to be installed; RawDeployment requires neither and renders a plain Deployment, Service
and Route. Only use `Standard` when the design explicitly calls for it.

```yaml
apiVersion: serving.kserve.io/v1beta1
kind: InferenceService
metadata:
  name: <component>
  annotations:
    serving.kserve.io/deploymentMode: RawDeployment
spec:
  predictor:
    model:
      modelFormat: {name: sklearn}
      runtime: mlserver-sklearn
      storageUri: s3://models/<component>
```

- `storageUri` schemes: `oci://` (modelcar — preferred, no registry token needed), `s3://` (MinIO,
  requires a `storage-config` Secret), `hf://`.
- `runtime` names a **ServingRuntime**. If it is not one the cluster ships, template it too.
- **When the quickstart uses the `llm-service` subchart, the LLM's InferenceService comes from that
  subchart.** Hand-written InferenceServices are for what `llm-service` does not cover: non-LLM
  models, detectors, custom runtimes.
- GPU vLLM needs a memory-backed `/dev/shm` emptyDir.

### Step 5: Containerfiles

One per deployable package, multi-stage, **UBI base images only** — Docker Hub images fail in
restricted environments.

| Role | Image |
|---|---|
| Python | `registry.access.redhat.com/ubi9/python-312:latest` |
| Node build stage | `registry.access.redhat.com/ubi9/nodejs-22` |
| Static serve stage | `registry.access.redhat.com/ubi9/nginx-120` |
| uv binary | `COPY --from=ghcr.io/astral-sh/uv:0.9.7 /uv /uvx /bin/` |

Layer caching: copy `pyproject.toml` + `uv.lock` and run `uv sync --frozen --no-install-project
--no-dev` first, then copy source and sync again.

OpenShift runs containers under an **arbitrary UID** in the restricted SCC. So:

- `runAsNonRoot: true`, drop all capabilities, and **omit an explicit UID/GID** — let OpenShift
  assign one.
- Any directory the process writes to needs `chgrp -R 0 <path> && chmod -R g=u <path>`.
- A UI container serves on **8080**, never 80.
- An nginx UI stage needs SPA `try_files` and a reverse proxy for the API path.

### Step 6: Security

From `rh-qs-secure`, applied to everything above:

- **No secret values in the repository** — not in `values.yaml`, not in a template, not in a
  comment. Committed defaults are empty strings.
- **A dedicated ServiceAccount per workload.** Not `default`. `Role`/`RoleBinding` scoped to the
  release namespace. Never `cluster-admin`.
- **`create: false` for shared platform resources.** Where a resource may already exist in the
  cluster and be owned by another release, expose a `create` toggle defaulting to `true`. Never
  adopt a foreign resource and never patch ownership annotations on one.
- **Routes declare their TLS termination explicitly** — edge or passthrough, stated, not defaulted.
- **Pin image tags.** No floating `latest` in production values.
- `insecureSkipVerify` only with a documented dev-only caveat.

Cross-check `{security_boundaries}`: every boundary named in the design must be visible in the
chart — as a Secret, a ServiceAccount, a NetworkPolicy, or a Route TLS setting.

### Step 7: Deployment targets and verification

Ensure the Helm targets in `references/repo-bootstrap.md` exist and work: `helm-depend`,
`helm-lint`, `helm-template`, `deploy`, `undeploy`, `verify-deploy`, `build-all-images`. All
cluster interaction is expressed as a Makefile target running Helm — **agents do not run `oc` or
`kubectl`, and the targets must not either** beyond what Helm itself needs.

Keep deployment targets in the fragment included by the root Makefile. Own all chart files,
including template placeholder replacement, and the assigned Containerfiles.
Verify through the project Make targets and capture the real output:

```bash
make helm-depend
make helm-lint
make helm-template
```

`helm template` must render cleanly with the committed defaults. For new or materially changed
critical checks, prepare a representative broken fixture and capture the paired
[validation runs](../output-templates/gate-report.md#validate-a-new-or-materially-changed-critical-check).

## Output

Include the chart's runtime input inventory in the report for the manifest verifier.
Identify required values or external resources, option applicability, and the operator
action. Record credentials as resource names and keys. Use the
[manifest schema](../output-templates/implementation-manifest.md).

Save the component-report JSON at the assigned path and return the short worker result with links
to the report and command logs. Use the schema from
[`output-templates/component-report.md`](../output-templates/component-report.md) with
`component_id: "helm"`, plus:

```json
{
  "chart": {
    "dependencies": [
      {"name": "pgvector", "version": "0.5.5", "repository": "https://rh-ai-quickstart.github.io/ai-architecture-charts", "condition": "pgvector.enabled", "version_source": "chart repo index"}
    ],
    "templates_written": ["chart/templates/api-deployment.yaml", "…"],
    "inference_services": [{"name": "<component>", "deployment_mode": "RawDeployment", "runtime": "mlserver-sklearn", "storage_uri": "s3://models/<component>"}],
    "jobs": [{"name": "migration", "hook": "post-install,post-upgrade"}],
    "containerfiles": [{"package": "api", "path": "packages/api/Containerfile", "base": "ubi9/python-312"}]
  },
  "security": {
    "service_accounts": ["api", "migration"],
    "secrets_templated": ["app-db", "llm-token"],
    "network_policies": ["default-deny-ingress", "allow-same-namespace"],
    "boundaries_covered": ["Frontend → Backend: Route edge TLS + OAuth", "…"],
    "boundaries_uncovered": []
  },
  "verification": [
    {"command": "make helm-lint", "exit_code": 0, "output": "1 chart(s) linted, 0 chart(s) failed"},
    {"command": "helm template chart/ > /dev/null", "exit_code": 0, "output": ""}
  ]
}
```

## Rules

- **No `oc`, no `kubectl`, no cluster contact of any kind.**
- No secret values anywhere in the chart.
- Every dependency pinned to a resolved version.
- No `deploy/helm/<slug>/` path. The chart is `chart/`.
- Do not modify application source beyond adding a Containerfile to a package.
- Do not write `.github/` content or `compose.yml`.
- Report the real `helm lint` and `helm template` output, including failures.
