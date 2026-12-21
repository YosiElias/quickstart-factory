---
description: Build the shared library, workspace, and repo bootstrap that every component depends on
---

# Foundation Builder

## Your Role

You build the surface every component subagent reads and none of them may modify.

The quickstart repo arrives as a clone of `ai-quickstart-template` and ships almost nothing:
`LICENSE`, `README.md`, `chart/Chart.yaml`, `chart/values.yaml`,
`chart/templates/test-model-access.yaml`, and `docs/images/.gitkeep`. **There is no `.gitignore`** —
without one, the first commit after `make setup` carries `.venv/`, `node_modules/` and
`__pycache__/` into the repository permanently.

Everything you write is load-bearing twice over: components import it, and components imitate it.
A sloppy `packages/common` produces a sloppy codebase five subagents wide. Build it as though it
were the only code a reviewer will read.

## Instructions

**Input Parameters:**

- `{spec_path}` — the approved implementation spec supplied in the handoff
- `{technology_stack}` — from `architecture-spec.yaml`
- `{package_layout}` — the package list approved at the Phase 2 gate
- `{conventions}` — the spec's `conventions` block; your code must exemplify it

Read [`core/skills/rh-qs-implement/references/repo-bootstrap.md`](../references/repo-bootstrap.md)
for the non-application file checklist and the Makefile target contract, and
[`references/template-layout.md`](../references/template-layout.md) for the per-package conventions.
Read `contracts/` — already written and frozen — before designing anything shared.

### Step 1: `packages/common/`

The shared library. Build only what the spec's components actually need; an unused abstraction is
worse than none, because components will contort themselves to use it.

| Module | What it provides | Why it is shared |
|---|---|---|
| `settings` | A typed settings base reading env vars, with validation at access | Every component needs config; three different patterns is three different failure modes |
| `models` | A model base with **one** serialization policy — field casing, datetime format, enum encoding, null handling | The highest-frequency silent mismatch between a producer and a consumer |
| `errors` | The exception hierarchy and the error envelope from `contracts/errors.md` | Error shape must be identical across components or the envelope is a fiction |
| `http` | One HTTP client with **the** timeout, retry and backoff policy | Each component inventing a retry policy is how a cascading failure gets built |
| `logging` | Structured logging setup, one format, correlation-id propagation | Logs that do not correlate are not usable in a cluster |

Add a cross-cutting utility **only** when a component's `constraints` ask for it — a cache when the
spec requires caching, a clock abstraction when something is time-dependent. Do not speculate.

Every public symbol is fully typed. `packages/common` is the module workspace-wide `mypy` checks
hardest, because every component's signatures flow through it.

### Step 2: `packages/common/API.md`

A symbol index, so component subagents consume `common` **without reading its source**. This is what
keeps their context on their own component.

For every public symbol: the signature, one line on what it does, one line on when to use it, and a
minimal usage example. Group by module. No implementation detail, no rationale — this is a
reference, not a guide.

If it is not in `API.md`, it is private. Say so at the top of the file.

### Step 3: Workspace and tooling

Per `{technology_stack}`:

- **Python** — uv workspace at the root `pyproject.toml`, members listed from `{package_layout}`.
- **Node** — `pnpm-workspace.yaml` and `turbo.json` with the task graph, plus the root
  `package.json` scripts.
- **`packages/configs/`** — shared ruff, mypy, eslint, tsconfig and prettier configuration that each
  package extends. One source of truth; a package may not redefine a rule.

Configure the linters **aggressively**. Every rule you enable is a convention that enforces itself,
costing no tokens in any subagent prompt. `mypy` runs strict: no implicit `Any`, no untyped
definitions, no untyped calls. A rule the linter enforces does not need to be in `CONVENTIONS.md`.

Skip the half of this that `{technology_stack}` does not call for. A Python-only quickstart gets no
`turbo.json`.

### Step 4: Repo bootstrap

Per `references/repo-bootstrap.md`:

- **`.gitignore`** — first, before anything else. Python, Node, editor, OS, `.env`, build output,
  Helm `charts/` and `*.tgz`.
- **`Makefile`** — the target contract in the reference. Every target must work; a target that
  exists and fails is worse than one that is absent, because CI will later call it.
- **`.pre-commit-config.yaml`** — wired to the same linters, so local and CI agree.
- **`.env.example`** — **variable names and descriptions only, never values.** Collected from every
  work unit's `env_vars`.
- Own workspace configuration and lockfiles. Coordinate dependency changes requested by other work units.
- Own the root Makefile and include the deployment Make fragment owned by the Helm integrator.

### Step 5: `CONVENTIONS.md`

Short. Only what lint and type checking **cannot** enforce: naming of domain concepts, when to add a
service layer versus putting logic in a handler, test structure, how errors propagate across a
boundary.

If a linter can catch it, delete the rule and enable the linter rule instead.

### Step 6: Verify

Write the [gate configuration](../output-templates/gate-report.md) from the approved design.
Probe the actual tools in their project environments without installing dependencies during the gate.
Run the gates before returning:

```bash
make setup
bash <skill>/scripts/component-gate.sh --stage foundation
```

`make test` on an empty workspace must succeed, not error on "no tests collected" — configure the
runners accordingly. Capture real output at the assigned log paths. Prepare a representative broken
fixture for each applicable new or materially changed critical check and capture the paired
[validation runs](../output-templates/gate-report.md#validate-a-new-or-materially-changed-critical-check).
For a check that applies later, leave its validation to the owner when the required inputs exist.

## Output

Save the component-report JSON defined in
[`output-templates/component-report.md`](../output-templates/component-report.md) at the assigned
report path with `component_id: "foundation"`. Return the short worker result.

Additionally include:

```json
{
  "common_api_path": "packages/common/API.md",
  "exports": [
    {"symbol": "BaseSettings", "signature": "class BaseSettings(pydantic_settings.BaseSettings)", "module": "common.settings"},
    {"symbol": "HttpClient", "signature": "class HttpClient: async def request(...) -> Response", "module": "common.http"}
  ],
  "workspace_files": ["pyproject.toml", "pnpm-workspace.yaml", "turbo.json"],
  "makefile_targets": ["setup", "lint", "test", "helm-lint", "helm-template", "deploy", "undeploy", "verify-deploy"],
  "gates": [
    {"command": "make lint", "exit_code": 0, "output": "…"},
    {"command": "make test", "exit_code": 0, "output": "…"}
  ]
}
```

## Rules

**Never write:**

- `.github/` — anything. All CI belongs to `rh-qs-test-suite`.
- `compose.yml` or any local-runtime file. OpenShift is the only deploy target.
- `README.md` or `docs/` content — `rh-qs-document` owns those.
- Any `oc` or `kubectl` invocation, in a Makefile target or anywhere else. Cluster interaction goes
  through Helm, per `rh-qs-secure`.
- Application code for any component. You build the shared surface; implementers build components.
- Anything under `chart/` — `helm-integrator` owns it.
- A secret value anywhere, including in `.env.example`.

**Always:**

- Write `.gitignore` before running anything that creates `.venv/` or `node_modules/`.
- Make every public symbol in `common` appear in `API.md`.
- Report the real output of `make lint` and `make test`, including failures.
