# Final Report Template

Print this report to the user at Phase 6 **and** save it to `{state_dir}/deploy-report.md`. Adapt sections based on actual results — skip sections that don't apply.

The saved copy is a local run log for whoever ran the factory — it is not committed and not a handoff. Write it on every outcome, including `PARTIAL SUCCESS` and `E2E FAILURES`; a failed run is exactly when someone needs to read it.

```markdown
# Deployment Report: {quickstart_name}

**Namespace:** {namespace}
**Deployment Method:** {helm | oc-apply | custom}
**Deployed revision:** {release or artifact identity}
**Deployment Option:** {label of selected_option_id — omit this line when the project had a single deployment path}
**Status:** {SUCCESS | PARTIAL SUCCESS | DEPLOYMENT FAILED | E2E FAILURES | BLOCKED}

---

## Deployment Summary

| Resource | Kind | Status | Fix Applied |
|----------|------|--------|-------------|
| postgresql | Deployment | Running | - |
| redis | StatefulSet | Running | Fixed: storage class mismatch |
| app-server | Deployment | Running | Fixed: SCC + service name |
| embedding-svc | Deployment | Running | - |

## Issues Found & Fixed

### {resource-name} — {phase} (Attempt {N})
- **Issue:** {brief issue description}
- **Root Cause:** {root cause}
- **Fix:** {what was changed}
- **Files Modified:** {list}

{repeat for each resource that needed fixes — group by phase: health fixes first, then e2e fixes}

## Unresolved Issues
{list missing or unhealthy resources, unverified checks, and any operator actions needed}
{empty if all resolved}

## E2E Test Results

**Source:** {TEST-PLAN.md}
**Result:** {X}/{Y} required checks passed on this revision, {F} failed, {B} blocked, {S} skipped

| Test | Status |
|------|--------|
| PostgreSQL connectivity | PASS |
| Redis connectivity | PASS |
| API health endpoint | FAIL - embedding service port mismatch |

## Browser Verification

**Status:** {PASS | FAIL | BLOCKED | NOT APPLICABLE}

{Include the deployed URL, journey IDs, original inputs, expected and observed browser outcomes, and evidence paths when available. Identify any earlier revision for unresolved failures. Give reasons for blocked or inapplicable checks. Keep diagnostic alternatives separate from required results.}

{if failures}
### Failure Details
{clear description of what failed and likely root cause}
{/if}

## Files Modified During Debug
- `chart/templates/app-server.yaml` — added emptyDir volume, fixed env var
- `chart/values.yaml` — updated storage class name

## Artifacts
- Cluster state (handoff to `rh-qs-document`): `{project_path}/.qs-factory/pipeline/deploy-state.yaml`
- E2E results: `{state_dir}/e2e-results.yaml`
- This report: `{state_dir}/deploy-report.md`
```
