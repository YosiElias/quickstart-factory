---
name: rh-qs-implement
description: Turn an approved architecture design into a complete, working OpenShift AI quickstart — contracts, application packages, tests, and the full Helm surface. Reads .qs-factory/designs/architecture-spec.yaml and architecture-diagram.mmd, freezes interface contracts, then assigns an owner per component and builds in dependency order. Use when the design phase is done and the quickstart repo exists.
argument-hint: <quickstart-slug>
allowed-tools: Bash, Read, Write, Edit, Glob, Grep, Agent, AskUserQuestion
---

# rh-qs-implement

**Category:** `implementation/`

## Goal

Produce a complete, working quickstart application from the architecture design: application
packages, interface contracts, tests, and the entire Helm surface — all passing local quality gates.
**This skill never contacts a cluster.** Done means code and charts are complete and green locally.

## Input

The quickstart slug. Everything else is derived from two co-equal sources of truth inside the
quickstart repo:

| File | What it carries |
|------|-----------------|
| `.qs-factory/designs/architecture-spec.yaml` | `components[]` with `type`, `role`, `technology`, `delivery`, `constraints`, `kb_sources`, `dependencies`; plus `technology_stack`, `integration_patterns`, `testing_strategy` |
| `.qs-factory/designs/architecture-diagram.mmd` | The Mermaid view of the system, including component relationships, interfaces, and flows. **Edge direction is authoritative** when declared `dependencies` are ambiguous or circular |

Component count, names, types and technologies are quickstart-specific. Derive them from the
design files. When a PRD exists, use its primary flows and examples to check that the design
supports the intended user outcomes. Surface conflicts with the approved design for resolution.

## Where this runs

Resolve the canonical checkout at `.rhoai-qs/<slug>/`. Work in the candidate checkout recorded
in the [run state](./references/run-state.md). Quickstart pipeline artifacts use `.qs-factory/...`. Subagent prompt paths are given from the factory root
(`core/skills/rh-qs-implement/...`). See
[pipeline-convention.md](../../../docs/foundation/pipeline-convention.md#where-skills-run-and-why-it-matters-for-paths).

The repo arrives as a clone of
[ai-quickstart-template](https://github.com/rh-ai-quickstart/ai-quickstart-template) plus
`.qs-factory/`. The template ships only `LICENSE`, `README.md`, `chart/Chart.yaml`,
`chart/values.yaml`, `chart/templates/test-model-access.yaml` and `docs/images/.gitkeep` — this skill
bootstraps everything else.

## Scope

**In scope:** application packages, shared libraries, tests, contract files, Containerfiles, and the
entire Helm chart.

**Out of scope — each owned by another skill:**

| Not written here | Owner |
|---|---|
| `.github/workflows/**` — all CI | `rh-qs-test-suite` |
| `README.md`, `docs/**` | `rh-qs-document` |
| Any `oc` or `kubectl` invocation | `rh-qs-secure` — agents use Helm/Makefile targets only |
| Cluster deployment and debugging | `rh-qs-debug-and-deploy` |
| `compose.yml` or any local-runtime file | Nobody — OpenShift is the only deploy target |

## Supporting documents

**Main agent reads:**

- [spec-template.md](./spec-template.md) — the `implementation-spec.yaml` schema (Phase 2)
- [output-templates/](./output-templates/) — one file per output format
- [subagents/README.md](./subagents/README.md) — each prompt's parameters and return schema
- [references/](./references/) — when a specific reference is needed

**Subagents read (pass by path, never read these yourself):** everything in `subagents/*-prompt.md`.

## Worker handoff

Use [subagents/README.md](./subagents/README.md) for role routing. In every dispatch, including the
examples below, expand `{worker_handoff}` with the candidate checkout, scoped task, approved file
list, applicable constraints and decisions, checks, pinned references, permitted write paths, and an
assigned artifact area under the run directory. Give each attempt its own report and log paths.
For paired check validation, give the owner a disposable fixture path outside the candidate within
that area. Supply paths to full specs, digests, interfaces, and prior evidence.
Include only the relevant instructions and decisions in the prompt. For slug resolution, omit the
checkout and artifact paths before the run exists.

Pass this delegation guidance as part of every worker's prompt.

> You may delegate well-scoped parts of your task to keep your context focused. Pass this guidance
> along with the relevant inputs and constraints when you delegate. Give helpers a subset of your
> write scope and their own paths within your assigned artifact area. Verify the results you use
> and retain responsibility for the assigned work.

Include the [shared result format](./subagents/README.md#shared-worker-result) in each dispatch that
produces artifacts. Workers save full reports and command logs at the assigned paths. Read only the
parts of the artifacts required for the next action. Read-only reviewers and verifiers may write
only to their assigned artifact paths. The slug resolver uses its own small resolution object.

## Workflow

```
- [ ] 0. Resolve the quickstart slug (validation-skill subagent)
- [ ] 1. Planner analyzes the approved design and identifies KB digest tasks
- [ ] 2. Planner drafts implementation-spec.yaml, independent reviewer reviews it → APPROVAL GATE
- [ ] 3. Author, independently review and freeze contracts, then build the foundation
- [ ] 4. Component loop — one owner per component, in build order, gate after each
- [ ] 5. Verifier checks contract enforcement across the finished packages
- [ ] 6. Helm integration (helm-integrator)
- [ ] 7. Write implementation-manifest.yaml, verify every criterion, checkpoint
```

---

### Phase 0 — Resolve the quickstart

Run `ls -1 ../ 2>/dev/null` (every entry is a quickstart — no filtering), then:

```python
Agent(
    description="Resolve which quickstart this implementation session is for",
    prompt=f"""
Read and follow instructions from:
core/skills/rh-qs-implement/subagents/validation-skill-prompt.md

User message: {user_message}
Existing slugs: {existing_slugs}
Is entry point: false
Calling skill: rh-qs-implement
{worker_handoff}
"""
)
```

Handle the result per
[validation-skill-template.md](../../../docs/foundation/validation-skill-template.md#main-agent-handling).
On `resolution: error`, tell the user the design phase must run first and stop.

Open or resume the [implementation run](./references/run-state.md) before planning. Use the recorded
checkout, baseline, and pinned design inputs for all worker dispatches.

### Phases 1–2 — Plan and approve

Dispatch the **implementation planner** with both design files, the pinned PRD when present, and exact
applicable user decisions. Read the planner's KB task list, dispatch the digest tasks, and give the
planner their file paths to draft the implementation spec. The planner owns revisions.

Require a [journey](./spec-template.md#journeys) for each primary workflow and required demo.
Have the reviewer independently start with only the user's inputs and available state, then trace
how each component obtains what it needs to produce the promised outcome. Check the source
requirements for omitted journeys. A missing capability blocks approval even if a worker calls
it a warning. Defer only the execution of checks that require a later environment.

Run `python3 <skill>/scripts/check_spec.py <spec-path>` on each revision sent to the independent
**spec reviewer**. Give the reviewer the same inputs and user decisions. Keep unchanged copies of each reviewed
spec and report so the reviewer can compare revisions. Route corrections to the planner and have the
reviewer recheck material changes and affected interfaces, including changes requested by the user.
Record each finding's fix or evidence-backed disposition. Continue while review makes progress.
If a blocker recurs without a new lead or needs a user decision, pause and record what is needed.
Before asking for approval, confirm the latest review has no open blockers and resolve blocking
`scope.open_questions`. Document remaining nonblocking warnings with their evidence and disposition
in the approval request.

Save a brief approval summary in the run directory. Include the decisions from `human_review`,
journey inputs and outcomes, criterion IDs, verification approaches, warnings, and deferrals. Name the
phase or owner for behavior a local check cannot observe. Link the summary and the retained copy
of the reviewed spec, with the copy's file SHA-256. Before recording explicit approval against the
working spec, check that it matches the reviewed file hash. For a material revision, recheck the
changes and present updated approval links. The [run state](./references/run-state.md) tracks the
approved plan revision through later evidence updates.

### Phase 3 — Contracts and foundation

The foundation and components build against reviewed, frozen contracts.

**contract-author** derives the interfaces *from the architecture spec*, not from the repo — a
generic quickstart repo contains nothing of the sort at this point:

```python
Agent(
    description="Author draft interface contracts",
    prompt=f"""
Read and follow instructions from:
core/skills/rh-qs-implement/subagents/contract-author-prompt.md

spec_path: {approved_spec_path}
architecture_spec_path: {pinned_architecture_spec_path}
contracts: {contracts_block_from_spec}
{worker_handoff}
"""
)
```

It writes real files under `contracts/`. **OpenAPI is hand-authored, never generated from the running
framework** — inverting that would mean the frontend cannot be built until the backend exists, and
every backend edit would silently reshape the frontend.

Send the concrete contract files, approved journeys and requirements to a separate read-only
[contract reviewer](./subagents/contract-reviewer-prompt.md). Require a trace from each critical
behavior to its provider, consumer, required state or side effect, and acceptance check.
Block freeze if any journey requires an unavailable input or operation. If the approved plan
itself prevents completion, return to Phase 2 for revision, review and approval.
Return gaps within the approved plan to the author and re-review the corrected files.
Freeze and record each contract hash only after review passes. Commit the reviewed contracts before
starting the foundation.

Use the same review when a frozen contract needs to change. For a material amendment, obtain and
record the exact user decision, affected old and new contract revisions, consumers and checks
in the run directory. Have the owner make the approved amendment and the verifier recheck the
affected work already built. Resume only after affected checks pass and unbuilt checks are
remapped to the revised contract.

**foundation-builder** then creates the shared surface that components may read but never modify:

```python
Agent(
    description="Build shared foundation and bootstrap the repo",
    prompt=f"""
Read and follow instructions from:
core/skills/rh-qs-implement/subagents/foundation-builder-prompt.md

spec_path: {approved_spec_path}
technology_stack: {technology_stack}
package_layout: {approved_package_layout}
conventions: {conventions_block_from_spec}
{worker_handoff}
"""
)
```

It produces `packages/common/` (with `API.md`, the symbol index subagents read instead of the
source), the workspace and lint configuration, the `Makefile`, `.gitignore`, and `CONVENTIONS.md` —
per [references/repo-bootstrap.md](./references/repo-bootstrap.md).

Run the gate (see below) before continuing. A broken foundation poisons every component after it.

---

### Phase 4 — Component loop

**Sequential, in `build_order`.** Quality over speed: each component is built against finished,
gate-passing predecessors.

For each `delivery: application` work unit, dispatch a **component-implementer** as its owner using
the shared prompt.

```python
Agent(
    description="Implement {component_id}",
    prompt=f"""
Read and follow instructions from:
core/skills/rh-qs-implement/subagents/component-implementer-prompt.md

component_id:            {component_id}
package_path:            {package_path}
work_unit:               {relevant_requirements_journey_steps_and_criteria_from_the_approved_spec}
contracts:               {contracts_it_owns_or_consumes}   # path + pinned content_hash
exports_required:        {signatures_this_component_must_expose}
upstream_packages:       {[{name, api_md_path, fake_path}, ...]}
common_api:              packages/common/API.md
conventions:             {applicable_project_conventions}
kb_digest_path:          {pinned_digest_for_this_component_or_none}
permitted_write_paths:   {literal paths owned by the work unit}
gates:                   {project_gate_command_using_the_absolute_factory_script_path}
prior_gate_report_path:  {path_if_fixing_a_failure}
{worker_handoff}
"""
)
```

`permitted_write_paths` defines the unit's write scope. Components use upstream public interfaces
(`API.md` and the in-memory fake). Check `acceptance_evidence` in the saved report against actual
command output. Route an empty `kb_applied` for a component with a digest back to its owner.

#### The gate

Run [the configured gate](./output-templates/gate-report.md) against the foundation and every
component. Verify the owner's criterion-to-command mappings against the approved behavior and run
the exact commands, then check the literal Git scope against the saved pre-task commit. For each
new or materially changed critical check, require a passing validation pair and review the fixture
change and both logs before recording a pass. Link the mappings, command output, and gate evidence
in the attempt report.

Route failures to the owner with the failed command and its output. Continue while the evidence
supports a distinct fix. Pause and record what is needed when the same failure recurs without a
new lead, a decision is needed, or tooling or configuration is blocked. Rerun once the blocker is
resolved. Save each attempt, commit passing work, and accept the commit in the run state before
dispatching the next unit.

### Phase 5 — Verify contract enforcement

Dispatch the **implementation verifier** against a stable candidate. Check the approved provider
and consumer behaviors, including the applicable generation, API/schema parity, and fake parity
checks. Validate each new or materially changed critical check when it first applies. Route
failures with evidence to the responsible owner and recheck the affected interfaces before
accepting the result.

### Phase 6 — Helm integration

```python
Agent(
    description="Build the Helm surface",
    prompt=f"""
Read and follow instructions from:
core/skills/rh-qs-implement/subagents/helm-integrator-prompt.md

spec_path:           {approved_spec_path}
chart_components:    {relevant_chart_work_units}
rhoai_components:    {relevant_rhoai_work_units}
app_packages:        {built_application_package_interfaces_and_runtime_inputs}
security_boundaries: {applicable_security_boundaries}
kb_digest_paths:     {pinned_digest_paths_for_helm_work}
{worker_handoff}
"""
)
```

Covers chart dependencies pinned to resolved versions, `values.yaml` wiring, app
Deployment/Service/Route templates, KServe InferenceServices for `delivery: rhoai`, migration and
seed Jobs, and Containerfiles. It replaces the template's placeholder
`chart/templates/test-model-access.yaml`.

Run the configured gate at the Helm stage, including `make helm-lint` and `make helm-template`.
Validate any new or materially changed critical checks. **No cluster contact, no `oc`, no `kubectl`.**

---

### Phase 7 — Verify, accept, and checkpoint

Dispatch the **implementation verifier** against the stable candidate to run the project gates
and criterion checks. For each approved journey, review the linked evidence and identify any
remaining deployment checks. Route missing functionality back for repair before delivery.
The verifier drafts the criterion updates, report and
[implementation manifest](./output-templates/implementation-manifest.md). Review the evidence,
route fixes to their owners, and have the verifier recheck the corrected candidate. Surface any
unverified criteria, material deviations and unresolved questions. When evaluating the skill,
record main-agent context, worker context where available, total token use, and verification
outcomes for comparison with another run.

The main agent commits the final manifest and report on top of the tested source and binds them
to that revision using the [run state](./references/run-state.md). For a dirty canonical checkout,
hand off the retained branch and verified delivery commit. Run the required
[Pipeline checkpoint](#pipeline-checkpoint) once the canonical checkout contains the verified
delivery.

---

## Guidelines

**DO**

- Treat the diagram as co-equal with the spec. Edge direction decides dependency disputes.
- Derive everything from the two design files. Any component name, count or package path that appears
  in this skill's own prose is an example, never a default.
- Pin each KB approach once, centrally, in Phase 2.
- Keep `conventions` under 30 lines. Longer, and subagents stop honouring it.
- Approve each criterion’s verification approach. Attach the exact command when the check exists.

**DON'T**

- Don't write `.github/` content, `compose.yml`, or any `oc`/`kubectl` call.
- Don't let the main agent write component code, fix gate failures, or read subagent prompt files.
- Don't let a component subagent write outside its own `package_path`.
- Don't proceed past Phase 2 without explicit user approval.
- Don't mark a criterion passed without its command output.

**Success criteria:** all applicable project gates pass; every contract has both provider and consumer verification green; `implementation-manifest.yaml`
is written; every acceptance criterion is `passed` or explicitly surfaced as unverified.

## References

- [spec-template.md](./spec-template.md) — `implementation-spec.yaml` schema
- [output-templates/](./output-templates/) — output formats
- [references/template-layout.md](./references/template-layout.md) — monorepo layout conventions
- [references/repo-bootstrap.md](./references/repo-bootstrap.md) — non-application files + Makefile contract
- [references/design-checklist.md](./references/design-checklist.md) — pre-build sanity checks
- [subagents/README.md](./subagents/README.md) — subagent index, parameters and return schemas
- All `subagents/*-prompt.md` — **pass by file path only, do NOT read directly**

## Pipeline checkpoint

Run the checkpoint:

```bash
python3 core/flow/pipeline-checkpoint.py --skill-name rh-qs-implement --qs-name {qs-name}
```
Print the dashboard link to the user:
"Pipeline dashboard updated — track progress at [dashboard.md](.rhoai-qs/{qs-name}/.qs-factory/flow/dashboard.md)"
