# Repo bootstrap — non-application files and the Makefile contract

What a quickstart repository needs that `ai-quickstart-template` does not ship. Built by
`foundation-builder` in Phase 3; the Helm targets live in a deployment Make fragment owned by `helm-integrator` in Phase 6.

`rh-qs-test-suite` reads the same Makefile contract when wiring CI, so a target named here must keep
its name and meaning.

## What the template ships

Only these:

```
LICENSE
README.md
chart/Chart.yaml                          # contains `my-quickstart` and `CONTRIBUTOR_NAME`
chart/values.yaml
chart/templates/test-model-access.yaml    # placeholder
docs/images/.gitkeep
```

Everything else below does not exist yet.

## File checklist

| File | Notes |
|---|---|
| `.gitignore` | **Write this first.** The template ships none, so anything run before it exists commits `.venv/`, `node_modules/` and `__pycache__/` permanently. Cover Python, Node, editor, OS, `.env`, build output, and Helm's `charts/` + `*.tgz`. |
| `Makefile` | The target contract below. |
| `pyproject.toml` | uv workspace root, members from the approved package layout. |
| `pnpm-workspace.yaml`, `turbo.json`, `package.json` | Node workspaces only. Skip entirely for a Python-only quickstart. |
| `packages/configs/` | Shared ruff, mypy, eslint, tsconfig, prettier. One source of truth; no package redefines a rule. |
| `.pre-commit-config.yaml` | The same linters the Makefile runs, so local and CI agree. |
| `.env.example` | **Variable names and descriptions only, never values.** Union of every work unit's `env_vars`. |
| `CONVENTIONS.md` | Only what lint and type checking cannot enforce. |
| Deployment Make fragment include | The root Makefile optionally includes the fragment until Helm integration supplies it. |

Never created here: `.github/` (owned by `rh-qs-test-suite`), `compose.yml` (no local runtime),
`README.md` content or `docs/` (owned by `rh-qs-document`).

## Makefile target contract

### Required

| Target | Contract |
|---|---|
| `setup` | Install all dependencies — `uv sync`, `pnpm install`. Idempotent. |
| `lint` | Every linter and formatter check across the workspace. Non-zero on any finding. |
| `typecheck` | Workspace type checks where applicable. Use the project configuration. |
| `test` | Unit and contract tests across the workspace. Must succeed on an empty workspace, not error on "no tests collected". |
| `helm-depend` | `helm dependency update` / `build` in `chart/`. |
| `helm-lint` | `helm lint chart/`. |
| `helm-template` | `helm template chart/` — must render with committed defaults, no `--set` required. |
| `deploy` | `helm upgrade --install` into `$(NAMESPACE)`. |
| `undeploy` | `helm uninstall`. |
| `verify-deploy` | Post-install health check, expressed through Helm or the application's own endpoints. |
| `build-all-images` | Build every package Containerfile, tagged `$(REGISTRY)/<name>:$(VERSION)`. |

### Conditional

| Target | When |
|---|---|
| `check-generated` | Generate into scratch space and compare against the candidate when it has generated interfaces. |
| `test-integration` | Cover one critical first-party flow when a local test harness is feasible. |
| `test-e2e` | `rh-qs-test-suite` adds this; implement does not. |
| `db-upgrade` | The quickstart has a database. |
| `push-all-images` | Images are published as part of the deploy path. |
| `verify-secrets` | Per `rh-qs-secure` — greps the tree and rendered templates for credential literals. |
| `check-lockfiles` | Lockfiles are committed and must stay in sync with manifests. |

### Variables

`NAMESPACE`, `REGISTRY`, `VERSION`, and model variables where the quickstart serves one:
`LLM`, `LLM_ID`, `LLM_URL`, `LLM_API_TOKEN`. Each gets a sensible default; none carries a secret.

### Rules

- **No `oc` and no `kubectl` in any target.** All cluster interaction is expressed as Helm. This is
  the `rh-qs-secure` rule and it applies to generated Makefiles exactly as it applies to agents.
- A target that exists must work. One that exists and fails is worse than one that is absent,
  because CI will later call it.
- No target depends on a local runtime.
- Targets are the only supported entry point — anything worth running twice becomes a target rather
  than a command in a README.
