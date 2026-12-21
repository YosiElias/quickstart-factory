---
name: rh-qs-debug-and-deploy
description: Deploy an AI Quickstart to OpenShift, fix infrastructure and application failures in dependency order, and verify end-to-end, including browser journeys for quickstarts with a UI
argument-hint: <qs-slug> [namespace]
allowed-tools: Bash, Read, Write, Edit, Agent, AskUserQuestion, WebSearch
---

# rh-qs-debug-and-deploy

**Category:** `deployment/`  

You are deploying an AI Quickstart to an OpenShift cluster, debugging any failures systematically in dependency order, and verifying end-to-end functionality.

## Goal

Deploy the quickstart, get all expected resources healthy, and pass the full test plan, including the main user journeys in a browser when the selected deployment has a UI.

## Input

This skill runs with the working directory at the **`quickstart-factory` repo root** — every path below is relative to it.

User provides:
- **Quickstart slug**: resolved in Phase 0. From it the skill derives the two paths used everywhere else:
  - `{project_path}` = `.rhoai-qs/{slug}` — the quickstart's own repo (application code, Helm charts, Makefile, deployment docs). Its `.qs-factory/pipeline/` subdirectory holds the files that must outlive a run.
  - `{state_dir}` = `.tmp/{slug}/debug` — all per-run working files (gitignored, rotated on every run).
- **Namespace** _(optional)_: Target OpenShift namespace. If omitted, the Cluster Access Validator subagent derives a unique default namespace (see Phase 1a).

## Critical Rules

1. **Use `-n <namespace>` explicitly on every oc/helm command**, except for the read-only namespace-enforcement probe in Phase 1a.
2. **Apply minimal fixes to infrastructure, configuration, or application code** to restore intended behavior. Preserve the supported workflows, interfaces, architecture, and security guarantees.
3. **The main agent handles user decisions.** Ask for operator-only inputs or access, a choice of deployment variant, or approval for a material change to intended behavior, architecture, security, or destructive actions outside the authorized deployment. Workers return the blocker, evidence, and requested action to the main agent.
4. **Use project-specific deployment commands** discovered by the Project Analyzer.

### When to keep working

Continue while fresh evidence supports a distinct diagnosis or fix, or confirms a transient prerequisite has recovered. Review previous attempts and record what changed and how the latest check responded. Attempt numbers track history. Pause the affected work when a failure recurs without a new lead, progress depends on a decision or input only the user can supply, or a safe next step is unavailable. Continue independent checks where possible. Ask the user only if they can unblock a concrete next step. Keep unresolved work visible in the final report.

## Workflow

> Worker prompt and output-template paths are relative to this skill directory. Pass the resolved prompt path to the worker so it can load the instructions.

### Phase 0: Resolve Quickstart Context

Before touching any files, resolve which quickstart this session is for. Run `ls -1 .rhoai-qs/ 2>/dev/null` (every entry is a quickstart — no filtering) and spawn the **validation-skill subagent**:

```python
Agent(
    description="Resolve which quickstart this deploy-and-debug session is for",
    prompt=f"""
Read and follow instructions from:
./subagents/validation-skill-prompt.md

User message: {user_message}
Existing slugs: {existing_slugs}
Is entry point: false
Calling skill: rh-qs-debug-and-deploy
"""
)
```

Handle the result per [validation-skill-template.md](../../../docs/foundation/validation-skill-template.md#main-agent-handling). If `resolution: error` (no slugs exist), tell the user to run the earlier pipeline stages first.

Once resolved, set `{project_path}` = `.rhoai-qs/{slug}` and `{state_dir}` = `.tmp/{slug}/debug` for every phase below.

### Phase 1: Pre-deployment Analysis

#### 1a. Spawn Cluster Access Validator Subagent

```python
result = Agent(
    description="Validate cluster access",
    prompt=f"""
Read and follow instructions from:
./subagents/cluster-access-validator-prompt.md

Slug: {slug}
Namespace: {namespace if provided, else ""}
"""
)
```

Use the returned `namespace` only on `cluster-access-status: passed`. On `blocked`, review the evidence. Handle recoverable issues and relay any operator action or decision to the user yourself. Pass any authorization back to the validator and recheck once the prerequisite changes. Treat an empty or invalid response as unverified, applying the same evidence-based retry policy before proceeding.

#### 1b. Create State Directory

```bash
if [ -d ".tmp/{slug}/debug" ]; then
  mv ".tmp/{slug}/debug" ".tmp/{slug}/debug.old.$(date +%Y%m%d-%H%M%S)"
fi
mkdir -p ".tmp/{slug}/debug"
mkdir -p ".rhoai-qs/{slug}/.qs-factory/pipeline"
```

Rotation only touches `{state_dir}`. The persistent health snapshot and saved test plan live under `{project_path}/.qs-factory/pipeline/`.

#### 1c. Spawn Project Analyzer Subagent

```python
Agent(
    description="Analyze project for deployment",
    prompt=f"""
Read and follow instructions from:
./subagents/project-analyzer-prompt.md

Project directory: {project_path}
State dir: {state_dir}
Namespace: {namespace}
"""
)
```

**Output**: `{state_dir}/deploy-analysis.yaml` with deploy commands, expected resources, dependency order

Read the analysis result. Understand the deployment method, components, and dependency graph.

#### 1d. Resolve Deployment Option

Some quickstarts document more than one mutually-exclusive way to deploy to OpenShift — in-cluster model serving vs. an external inference endpoint, GPU vs. CPU-only, full vs. minimal profile. Never guess which one the user wants.

```bash
yq eval '.deployment_options' {state_dir}/deploy-analysis.yaml
```

- **Field absent or `null`** — the project has a single deployment path. Nothing to ask; continue to runtime preflight.
- **Two or more options** — AskUserQuestion, one choice per entry, the `recommended: true` entry first:

  ```
  "This quickstart supports more than one deployment path. Which one should be deployed to {namespace}?

  {label} — {description}
  Requires: {requires}
  Why suggested: {rationale}"
  ```

Once the user chooses, update `{state_dir}/deploy-analysis.yaml` in place:

- Set `selected_option_id` to the chosen option's `id`
- Set the top-level `deploy_commands` to that option's `deploy_commands`

`deploy-analysis.yaml` is the single source of truth for the chosen path — do not write the selection anywhere else. Every later phase keeps reading `deploy_commands` exactly as before, so the deploy executor and fix applier need no knowledge of options.

#### 1e. Check runtime prerequisites

After option selection, spawn the Runtime Preflight Validator subagent:

```python
Agent(
    description="Check runtime prerequisites",
    prompt=f"""
Read and follow instructions from:
./subagents/runtime-preflight-prompt.md

Project path: {project_path}
State dir: {state_dir}
Namespace: {namespace}
"""
)
```

Continue only on `preflight-status: passed`. On `blocked`, review the returned unresolved inputs and resolve what you can. If the worker returns a `runtime_inputs_file`, ask the user to complete the marked fields at that absolute path, save, and confirm. Ask for any other operator-only actions the worker identified. Credential values belong in the file. Once the user reports completion, re-run the worker with the same state directory so it can verify the saved values and return any remaining blockers.

---

### Phase 2: Deploy

Pass the runtime preflight evidence and spawn the Deploy Executor subagent:

```python
Agent(
    description="Deploy to OpenShift",
    prompt=f"""
Read and follow instructions from:
./subagents/deploy-executor-prompt.md

Namespace: {namespace}
Project path: {project_path}
State dir: {state_dir}
Runtime preflight evidence: {state_dir}/runtime-preflight.yaml
"""
)
```

- `deploy-execute-status: success` → run the health scan.
- `deploy-execute-status: blocked` → resolve runtime-input blockers through Phase 1e. Handle other blockers using the reported evidence and any required operator decision. Resume when the prerequisite is verified.
- Failure or missing status → inspect the failed command, its output, and the current release state. Correct the cause or confirm a transient prerequisite has recovered before retrying. Resume from the incomplete work, accounting for any cluster changes already made. Report a failed or blocked deployment if the evidence supports no safe next step.

---

### Phase 3: Initial Health Scan

Spawn Health Scanner subagent:

```python
Agent(
    description="Scan namespace health",
    prompt=f"""
Read and follow instructions from:
./subagents/health-scanner-prompt.md

Namespace: {namespace}
Project path: {project_path}
Expected resources file: {state_dir}/deploy-analysis.yaml (read ONLY the expected_resources field)
"""
)
```

**Output**: `{project_path}/.qs-factory/pipeline/deploy-state.yaml`

Read `unhealthy_resources` and `missing_resources` from the state file.
- If both are empty → skip to Phase 5
- Otherwise → enter Phase 4

---

### Phase 4: Debug Loop

Use `dependency_order` from `{state_dir}/deploy-analysis.yaml` to sort unhealthy and missing resources, starting with those that have no dependencies.

**For each implicated resource**:

#### 4a. Spawn Debugger Subagent

```python
Agent(
    description=f"Debug {resource_name}",
    prompt=f"""
Read and follow instructions from:
./subagents/resource-debugger-prompt.md

Resource name: {resource_name}
Resource kind: {resource_kind}
Namespace: {namespace}
Project path: {project_path}
State dir: {state_dir}
Phase: health
Current attempt number (attempt_number): {attempt_number}
Failure evidence: {latest_scan_or_e2e_result}
"""
)
```

**Output**: `{state_dir}/debug-{resource_name}.yaml` with the evidence and proposed fix for this attempt. If the debugger reports a blocker without a proposed fix, handle it using the criteria in “When to keep working.”

#### 4b. Spawn Fix Applier Subagent

Extract deploy commands to pass to the fix applier:

```bash
yq eval '.deploy_commands' {state_dir}/deploy-analysis.yaml
```

```python
Agent(
    description=f"Fix {resource_name}",
    prompt=f"""
Read and follow instructions from:
./subagents/fix-applier-prompt.md

Debug report: {state_dir}/debug-{resource_name}.yaml
Namespace: {namespace}
Project path: {project_path}
State dir: {state_dir}
Deploy commands: {deploy_commands}
Phase: health
Current attempt number (attempt_number): {attempt_number}
Approved scope change (if any): {approved_change}
"""
)
```

**Output**: `{state_dir}/fix-{resource_name}.yaml` updated with a `health_attempt_{N}` entry when the fix is attempted

If the applier returns `fix-status: needs-user`, review the proposed change and ask the user only for the decision that prevents progress. If authorized, pass the approved change back to the applier. If it returns `fix-status: stalled`, use its evidence to look for a distinct lead or report the blocker.

#### 4c. Re-scan Health

Spawn Health Scanner subagent (same as Phase 3) to re-scan ALL resources.

**Output**: Updated `{project_path}/.qs-factory/pipeline/deploy-state.yaml`

#### 4d. Evaluate Result

Use the latest scan and the attempt history to decide what to do next:

- **Resource healthy** → move to the next issue from the latest scan.
- **Still failing and fresh evidence supports a distinct fix** → return to 4a with the new evidence and next attempt number.
- **Work stalled or a decision is needed** → record the observed failure, fixes tried, and any operator decision or input needed. Leave the issue open while checking work that can proceed independently.

Run any applicable E2E tests against the deployment that is available. Carry missing or unhealthy resources forward into the final report.

---

### Phase 5: E2E Testing & Debug

Use the original test plan and the selected deployment's approved journeys from
`{project_path}/.qs-factory/pipeline/implementation-spec.yaml`. Check the PRD, design and
documentation for omitted journeys or older specs. Preserve the inputs, steps and expected
outcome of each scenario across attempts. Run first-use scenarios before other checks consume
their starting state.

#### 5a. Run E2E Tests

Spawn E2E Tester subagent:

```python
Agent(
    description="Run E2E tests",
    prompt=f"""
Read and follow instructions from:
./subagents/e2e-tester-prompt.md

Project path: {project_path}
State dir: {state_dir}
Namespace: {namespace}
"""
)
```

**Output**: `{state_dir}/e2e-results.yaml`

For UI deployments, require browser interaction from normal entry through sign-in and return
when applicable, then through the user action and visible result. If image input is unavailable,
use browser automation with DOM or accessibility snapshots, controls and visible text. Verify
that the expected controls are usable. API calls and bundle inspection are diagnostic only.
If the worker lacks browser access, use its route, steps and expected outcomes to complete the
walkthrough yourself. Update the results, totals and UI status on every affected retest. Request
operator-only access when needed. Record inaccessible steps and the reason.

Compare each result with the original scenario. An observed mismatch (including a login loop,
missing control or incorrect answer) is a failure. Keep it failed until that scenario passes,
even when a later attempt is blocked. Record alternate inputs or paths as diagnostics under
the original check. Never count them as passes or move an unmet expectation to a separate
optional check. Handle material changes to intended behavior under Critical Rule 3.

Read the results:
- All required checks passed on the current revision and `ui_verification.status` is `pass` or confirmed `not_applicable` → go to Phase 6.
- Failures → read `failure_summary` to identify the affected resource or application component and enter 5b.
- Blocked, skipped, or missing results → recover the checks where possible. Carry unresolved coverage into Phase 6.

#### 5b. E2E Debug Loop

Reuse the debugger and fix applier from Steps 4a–4b with `Phase: e2e` for each implicated resource or application component in dependency order. Pass the failing steps and actual versus expected results. Re-scan namespace health after any attempt that could have changed the deployment and handle regressions through Phase 4. Verify the updated rollout and re-run the affected check. Resolve the failure only when that check passes, including the browser journey for UI failures. Apply the same evidence-based stopping conditions to persistent failures and blocked checks. Run Phase 5a on the final deployed revision after repairs to establish the final result.

The debug/fix files (`{state_dir}/debug-{resource_name}.yaml`, `{state_dir}/fix-{resource_name}.yaml`) are the same files used in Phase 4. E2E attempts are written under `e2e_attempt_N` keys — separate from `health_attempt_N` keys, so full history is preserved.

---

### Phase 6: Final Report

**Read `output-templates/final-report-template.md` before continuing** for report format.

Generate the final report including:
- Deployment status and final deployed revision. Reconcile test IDs, inputs, expected outcomes and totals with the plan and approved journeys. Report success only when the latest health scan shows all expected resources healthy and every required check, including applicable browser journeys, passed on that revision.
- Deployment option deployed (read `selected_option_id` from `{state_dir}/deploy-analysis.yaml`; omit when the project had a single path)
- Resources deployed and final state
- Issues found and fixes applied (read from `{state_dir}/fix-*.yaml` files)
- E2E results, including observed browser outcomes and any evidence paths
- Failed, skipped, and blocked checks with their reasons and any required operator action
- Files modified during debugging

Print it to the user **and** write the same content to `{state_dir}/deploy-report.md`. Write it on every outcome, including partial success and E2E failures.

---

## Important Guidelines

### DO:
- Always use `-n <namespace>` on every oc/helm command
- Use project-specific deploy commands from analysis (not generic templates)
- Ask the user which deployment option to use when the analyzer found more than one (Phase 1d), and report which one was deployed
- Fix resources in dependency order (leaves first)
- Read `unhealthy_resources` field first from state file
- Let subagents handle diagnosis and fixing — keep orchestration clean

### DON'T (never do any of these):
- Never read subagent prompt files in the main agent
- Never hardcode generic helm install / oc apply commands
- Never deploy a project that has `deployment_options` without a `selected_option_id` recorded in `{state_dir}/deploy-analysis.yaml`
- Never record the selected deployment option anywhere other than `{state_dir}/deploy-analysis.yaml`
- Never change the intention of the original application flow
- Never skip health scan after a fix (always re-scan full namespace)

## References

- [output-templates/deploy-analysis-template.md](./output-templates/deploy-analysis-template.md)
- [output-templates/deploy-state-template.md](./output-templates/deploy-state-template.md)
- [output-templates/debug-report-template.md](./output-templates/debug-report-template.md)
- [output-templates/fix-report-template.md](./output-templates/fix-report-template.md)
- [output-templates/e2e-results-template.md](./output-templates/e2e-results-template.md)
- [output-templates/final-report-template.md](./output-templates/final-report-template.md)
- [subagents/<subagent-prompt>.md](./subagents/<subagent-prompt>.md) — pass by file path only, do NOT read directly

## Pipeline checkpoint

Run the completion checkpoint only when the final report status is `SUCCESS`:

```bash
python3 core/flow/pipeline-checkpoint.py --skill-name rh-qs-debug-and-deploy --qs-name {qs-name}
```
Print the dashboard link to the user:
"Pipeline dashboard updated — track progress at [dashboard.md](.rhoai-qs/{qs-name}/.qs-factory/flow/dashboard.md)"
