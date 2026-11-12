# Output template — gate report

**Produced by:** [`scripts/component-gate.sh`](../scripts/component-gate.sh)
**Consumed by:** the main agent, and — on failure — appended verbatim to the retry prompt

The gate is a shell script: no LLM, no judgement. It prints a fixed-shape report to stdout and exits
non-zero if any check failed.

```
bash core/skills/rh-qs-implement/scripts/component-gate.sh <package_path> [attempt]
```

Run from the quickstart repository root. It assumes the worktree was **clean when the subagent
started** — the main agent commits after each passing gate, which is also what keeps the audit trail
from work unit to the agent that wrote it. Without that, the previous component's files read as
out-of-scope changes.

```
=== component-gate: packages/api (attempt 1) ===

[PASS] scope         no changes outside packages/api
[PASS] ruff          0 issues
[PASS] ruff-format   formatted
[FAIL] mypy          2 error(s)
[SKIP] tsc           no TypeScript in this workspace
[FAIL] pytest        1 failed, 23 passed
[SKIP] vitest        no JavaScript tests in this workspace
[PASS] generated     contract-derived code matches
[SKIP] helm          chart/templates not populated yet

--- mypy ---
packages/tools/src/tools/predict.py:41: error: Argument 1 to "fetch" of "DataFetch" has
  incompatible type "list[str]"; expected "list[int]"  [arg-type]
packages/tools/src/tools/predict.py:52: error: Missing return statement  [return]

--- pytest ---
FAILED packages/api/tests/test_openapi_contract.py::test_paths_match
  AssertionError: path /api/v1/items/{id} present in contracts/openapi.yaml but not served

=== RESULT: FAIL (2 of 9 checks) ===
```

## The checks

Each earns its place by catching one specific failure.

| Check | Scope | Catches |
|---|---|---|
| `scope` | `git status --porcelain`, filtered to paths outside the component's package | A subagent "helpfully" editing `packages/common`, `contracts/`, the chart, or a sibling package. **The single highest-value check.** |
| `ruff` + `ruff-format` | workspace-wide | Style drift, unused imports, obvious bugs |
| `mypy` | **workspace-wide, not just this package** | Cross-package signature mismatch — the exact integration failure this design exists to prevent |
| `tsc` | workspace-wide, if TypeScript exists | The same, for the frontend |
| `pytest` / `vitest` | **workspace-wide** | A change that broke an already-finished component |
| `generated` | snapshot every non-ignored file, run `make generate`, compare | Committed generated code drifting from the frozen contract. A plain `git diff` cannot be used — the component's own work is uncommitted too. |
| `helm` | `helm lint` + `helm template`, skipped until chart templates exist | Broken templates |

Workspace-wide is deliberate on `mypy` and the test runners. A per-package check would pass while
component N silently broke component N-2.

## How the main agent uses it

- **Exit 0** — record the report, move to the next work unit.
- **Non-zero** — re-spawn **the same subagent** with the full report appended and `attempt: n+1`.
  Maximum 2 retries.
- **Still failing after 2 retries** — stop the phase and show the user the last report.

The main agent **never hand-fixes a gate failure.** Doing so makes it the silent author of code
nobody reviewed and destroys the trail from work unit to the agent that wrote it.

A `[FAIL] scope` is never retried blindly: the stray changes are reverted first, because retrying on
top of them bakes the violation in.
