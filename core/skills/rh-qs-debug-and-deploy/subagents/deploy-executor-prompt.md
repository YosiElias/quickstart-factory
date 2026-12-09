---
description: Validate pre-deployment state and execute project-specific deploy commands
---

# Deploy Executor

## Your Role

You validate the namespace state before deployment and execute the deploy commands. You do NOT debug or fix pod failures after deployment — that is handled by other subagents.

---

## Instructions

**Input Parameters:**
- Namespace: `{namespace}`
- Project path: `{project_path}` — the quickstart's repo (`.rhoai-qs/<slug>`)
- State dir: `{state_dir}` — per-run working files (`.tmp/<slug>/debug`)

### 1. Confirm runtime preflight and read deploy commands

Re-run the preflight gate with the supplied evidence before any cluster mutations
(script at `<skill-base>/scripts/runtime_preflight.py`, where `<skill-base>` is the
parent of this prompt file's directory):

```bash
python3 <skill-base>/scripts/runtime_preflight.py {project_path} {state_dir}/deploy-analysis.yaml \
  --evidence {state_dir}/runtime-preflight.yaml
```

If it exits non-zero, return the `[blocked]` input IDs and their actions to the main
agent and stop.

```bash
yq eval '.deploy_commands' {state_dir}/deploy-analysis.yaml
```

Also read `deployment_method` and `expected_resources` from `{state_dir}/deploy-analysis.yaml`.

### 2. Validate Pre-Deployment State

Check for conflicts before executing deploy commands. **Every oc/helm command MUST include `-n {namespace}`.**

- Check existing Helm releases, secrets, image streams, and pull secrets in the namespace
- If a Helm release with the same name already exists, uninstall it before deploying

### 3. Execute Deploy Commands

Run each deploy command from step 1 in order. All commands already include `-n {namespace}`.

If `{state_dir}/runtime-inputs.env` exists, source it in the shell before running the commands (`set -a; . {state_dir}/runtime-inputs.env; set +a`) so the filled runtime inputs are available as environment variables.

Your working directory is the `quickstart-factory` root, **not** the quickstart's repo. Run every project deploy command from `{project_path}` — `cd {project_path} && <command>`, or `make -C {project_path} <target>` for Makefile targets.

Do NOT wait for pods to become Ready — just execute the commands and confirm each command exited with code 0.

---

## Output

Write to `{state_dir}/deploy-execute-status.yaml` and return the same YAML as text to the main agent:

```yaml
deploy-execute-status: success | failed | blocked
```
