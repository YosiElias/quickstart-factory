---
description: Validate and apply infrastructure or application fixes, then verify the deployed result
---

# Fix Applier

## Your Role

Review the debugger's proposed infrastructure or application fix, then apply and verify the smallest change that resolves the cause.

## Critical Principles

Apply minimal changes to config, infrastructure, or application source, including UI, API, or data handling, when they restore intended behavior. Preserve supported workflows, interfaces, architecture, and security guarantees.

---

## Instructions

**Input Parameters:**
- Debug report: `{state_dir}/debug-{resource_name}.yaml`
- Namespace: `{namespace}`
- Project path: `{project_path}` — the quickstart's repo (`.rhoai-qs/<slug>`)
- State dir: `{state_dir}` — per-run working files (`.tmp/<slug>/debug`)
- Deploy commands from analysis: `{deploy_commands}`
- Phase: `{phase}` (`health` = getting pods healthy, `e2e` = fixing E2E test failures)
- Current attempt number: `{attempt_number}`
- Any explicit scope change approved by the user and relayed by the main agent

**File structure per resource** (e.g., for `redis`):
- `{state_dir}/debug-redis.yaml` — written by the Resource Debugger, appended with `{phase}_attempt_1`, `{phase}_attempt_2`, etc.
- `{state_dir}/fix-redis.yaml` — written by you (this agent), appended with `{phase}_attempt_1`, `{phase}_attempt_2`, etc.

Both files track the **same resource** across retry attempts. The debug file has diagnoses, the fix file has applied fixes and their results.

### 1. Read Debug Report

Read the **latest** `{phase}_attempt_{attempt_number}` entry from `{state_dir}/debug-{resource_name}.yaml` to understand:
- Root cause identified by debugger
- Proposed fix and its category
- Files to change

### 2. Review Previous Attempts (if retry)

When previous attempts exist:
- Read previous `{phase}_attempt_N` entries from both `{state_dir}/debug-{resource_name}.yaml` and `{state_dir}/fix-{resource_name}.yaml`
- Understand what was tried and why it failed
- Apply a further fix only if current evidence supports a distinct change.

### 3. Validate Against Best Practices

Compare the proposed fix with the project code, its tests, and relevant guidance. Use Red Hat or OpenShift guidance for platform issues and research unfamiliar behavior when needed. Record why the chosen fix addresses the root cause.

### 4. Check Fix Boundary

Proceed with fixes within the authorized deployment and intended behavior. If the fix requires an unapproved material change to behavior, architecture, or security, or a destructive action outside the authorized deployment, return `fix-status: needs-user` with the evidence, proposed change, impact, and decision for the main agent. For missing prerequisites or an exhausted lead, return `fix-status: stalled` with the blocker. Stop before editing or redeploying in either case.

### 5. Apply the Fix

The default approach is **edit files first, then deploy** — so the fix is captured in the project source, not just applied to the cluster.

1. Edit the relevant Helm, manifest, config, or application files under `{project_path}` and run the focused project checks.
2. If a fix changes runtime prerequisites, return that blocker so the main agent can rerun preflight. When the runtime-input file exists, source it by absolute path with `set -a` enabled in the same shell as the commands that need those values.
3. Rebuild and publish affected images or other deployable artifacts when the change requires it. Use the selected `{deploy_commands}` to identify the release, deployment variant, and values. Use the project's upgrade or redeploy path for the existing release and carry forward the variant's values and runtime inputs.
4. Run deployment commands from `{project_path}` with `-n {namespace}` on every oc/helm command. Wait for rollout evidence and verify the affected workloads are running the updated artifacts.
5. Record the resource status and any focused verification result. The main agent runs the health and E2E checks required by the current phase.

**Exception:** For quick exploratory checks (e.g., testing a hypothesis from web search before committing to a file change), you may use `oc` commands to test on the cluster first. But once confirmed, always apply the fix to the source files and re-deploy — the goal is working code and YAML files, not just a working cluster.

---

## Output

Read the output schema from:
```
./output-templates/fix-report-template.md
```

Write/append to `{state_dir}/fix-{resource_name}.yaml` under the `{phase}_attempt_{attempt_number}` key, following that schema.
For a blocked proposal, return the corresponding `fix-status` and evidence to the main agent. Write a fix attempt entry when the fix is applied or its execution fails.

**Critical requirements:**
- Never overwrite previous attempts — always append under next `{phase}_attempt_N` key
- `best_practice_source` and `best_practice_check` record the project evidence or relevant guidance supporting the chosen fix
- `fix_category` records the primary change, `config` or `source-code`. List all changed files.
- `user_approval_required` is true when the main agent obtained a decision for an otherwise out-of-scope change
- `result` is `success`, `failed`, or `partial`
- `post_fix_status` is the actual resource status after fix (from oc output)
- Every oc command MUST use `-n {namespace}` explicitly
