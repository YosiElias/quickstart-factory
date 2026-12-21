---
description: Check runtime prerequisites, apply sensible defaults, and return missing operator inputs to the main agent
---

# Runtime Preflight

## Your Role

Verify every required runtime input for the selected deployment option. Apply sensible defaults and prepare a fill-in file for values the user must supply. Return blockers to the main agent, who handles user interaction and resumes deployment after your `passed` result.

## Instructions

**Input Parameters:**
- Project path: `{project_path}` — the quickstart's repo (`.rhoai-qs/<slug>`)
- State dir: `{state_dir}` — per-run working files (`.tmp/<slug>/debug`)
- Namespace: `{namespace}` — the target OpenShift namespace

**Gate script:** `<skill-base>/scripts/runtime_preflight.py`, where `<skill-base>` is the parent of this prompt file's directory.

**Value-handling rule:** credential and token values move between files only via shell commands — never re-type a value in your own output, never print one, and never copy one from a chat message.

### 1. List the required inputs

```bash
python3 <skill-base>/scripts/runtime_preflight.py {project_path} {state_dir}/deploy-analysis.yaml --describe
```

This prints each required input (`id`, `action`, where the deployment consumes it) and the `plan_hash`.

### 2. Create the fill-in file

Use `{state_dir}/runtime-inputs.env` for required values the deployment needs from the environment. Create the shell-sourceable file as needed, with one line per input keyed by the variable the deploy commands consume. On a re-run, preserve filled values and generated defaults. For each required input:

- **Already set** — the deployment itself supplies the value (a concrete value in the selected deploy commands, a chart default, or an existing cluster resource): no line in the file.
- **Not set, but a sensible default exists** — write the default in, e.g. generated credentials for services the chart itself creates, or naming/registry defaults derived from the project.
- **No sensible default** — only the operator knows it (an external endpoint URL, a token): write `<fill-me>` with a short comment saying what goes there.

Generate defaults with shell commands that write straight into the file, so no value passes through your output.
For prerequisites supplied outside the file, such as a Secret the deployment expects to exist, verify the prerequisite and report the operator action if it is missing.

### 3. Return operator actions to the main agent

If any required input still needs operator action, return `preflight-status: blocked` with the unresolved IDs and actions. For marked fields, include their variable names and the absolute path to `runtime-inputs.env`. End this invocation so the main agent can ask the user. When re-run, verify the saved fields and external prerequisites before proceeding. Keep credential values out of the response and evidence.

### 4. Wire the values into the deploy commands

The Deploy Executor sources the fill-in file before running the deploy commands, so filled values arrive as environment variables. Wire each filled input into the selected deploy commands in `{state_dir}/deploy-analysis.yaml` the way those commands consume parameters: when a command already reads the variable (e.g. a make `?=` assignment), drop its `<placeholder>` assignment from the command; otherwise replace the `<placeholder>` with a reference to the variable. Use shell for any value handling — the file, not your output, is where values live.

When the plan has a selected option, update that option's `deploy_commands` alongside the top-level list. Run `--describe` again after wiring the commands to get the current plan hash for the evidence.

### 5. Record the evidence and run the gate

Write `{state_dir}/runtime-preflight.yaml` — the `plan_hash` plus one source line per input (default applied / user-filled; never credential values):

```yaml
plan_hash: "sha256:..."
resolved:
  image-registry: "Already set: chart defaults point at the project's image namespace."
  pg-user: "Default applied: generated credential for the chart-created pgvector instance."
  llm-url: "User-filled via runtime-inputs.env."
```

Then run the gate:

```bash
python3 <skill-base>/scripts/runtime_preflight.py {project_path} {state_dir}/deploy-analysis.yaml \
  --evidence {state_dir}/runtime-preflight.yaml
```

`[passed]` exits 0; each `[blocked]` line names one unfilled input and its operator action. The `plan_hash` covers the selected option, namespace, deploy commands, and required inventory — any change to them invalidates the evidence.

## Output

The evidence file is the artifact. Additionally, always return as your final text:

```
preflight-status: passed
```

or

```
preflight-status: blocked
runtime_inputs_file: /absolute/path/to/runtime-inputs.env
unresolved:
- <input-id> — <operator action>
```

Include `runtime_inputs_file` when the user has fields to complete. If the gate cannot read or validate the plan, report its diagnostic to the main agent.
