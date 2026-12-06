---
name: rh-qs-implement
description: Turn an approved architecture design into a complete, working OpenShift AI quickstart — contracts, application packages, tests, and the full Helm surface. Reads .qs-factory/designs/architecture-spec.yaml and architecture-diagram.mmd, freezes interface contracts, then builds one component per subagent in dependency order. Use when the design phase is done and the quickstart repo exists.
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
design files. The Phase 2 reviewer may consult the PRD if available.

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

Use [subagents/README.md](./subagents/README.md) for role routing. Include the checkout path,
the approved work unit (or draft planning inputs), exact applicable user decisions, pinned contract
and KB references, upstream public interfaces, and permitted write paths. Workers return a short
status, artifact paths, and any decision or blocker. Read-only reviewers and verifiers may write
reports only to their assigned output paths.

## Workflow

```
- [ ] 0. Resolve the quickstart slug (validation-skill subagent)
- [ ] 1. Planner analyzes the approved design and identifies KB digest tasks
- [ ] 2. Planner drafts implementation-spec.yaml, independent reviewer reviews it → APPROVAL GATE
- [ ] 3. Author, independently review and freeze contracts, then build the foundation
- [ ] 4. Component loop — one subagent per component, in build order, gate after each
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
"""
)
```

Handle the result per
[validation-skill-template.md](../../../docs/foundation/validation-skill-template.md#main-agent-handling).
On `resolution: error`, tell the user the design phase must run first and stop.

Open or resume the [implementation run](./references/run-state.md) before planning. Use the recorded
checkout, baseline, and pinned design inputs for all worker dispatches.

### Phases 1–2 — Plan and approve

Dispatch the **implementation planner** with both design files, the optional PRD, and exact
applicable user decisions. Dispatch the KB digest tasks it identifies, then return the pinned
digests to the planner to draft the implementation spec. The planner owns revisions.

Run `python3 <skill>/scripts/check_spec.py <spec-path>` before presenting the plan. Send the draft to the independent **spec reviewer** with the same inputs. Resolve conflicts and
return corrections to the planner. Present the revised `human_review`, criterion IDs and expected
behavior, verification approaches, and remaining questions to the user. Resolve blocking questions and obtain explicit
approval before Phase 3. Save the approved revision and exact decision in the run state.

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

spec_path: .qs-factory/pipeline/implementation-spec.yaml
architecture_spec_path: .qs-factory/designs/architecture-spec.yaml
contracts: {contracts_block_from_spec}
"""
)
```

It writes real files under `contracts/`. **OpenAPI is hand-authored, never generated from the running
framework** — inverting that would mean the frontend cannot be built until the backend exists, and
every backend edit would silently reshape the frontend.

Send the concrete contract files and approved requirements to a separate read-only
[contract reviewer](./subagents/contract-reviewer-prompt.md). Require a trace from each critical
behavior to its provider, consumer, required state or side effect, and acceptance check.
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

spec_path: .qs-factory/pipeline/implementation-spec.yaml
technology_stack: {technology_stack}
package_layout: {approved_package_layout}
conventions: {conventions_block_from_spec}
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

For each `delivery: application` work unit, spawn **component-implementer** — one parameterized
prompt for every component, because identical instructions are themselves a consistency mechanism:

```python
Agent(
    description="Implement {component_id}",
    prompt=f"""
Read and follow instructions from:
core/skills/rh-qs-implement/subagents/component-implementer-prompt.md

component_id:            {component_id}
package_path:            {package_path}
work_unit:               {work_unit_block_from_implementation_spec}
contracts:               {contracts_it_owns_or_consumes}   # path + pinned content_hash
exports_required:        {signatures_this_component_must_expose}
upstream_packages:       {[{name, api_md_path, fake_path}, ...]}
reference_package:       {previously_built_package_path_or_none}
common_api:              packages/common/API.md
conventions:             {conventions_block_verbatim}
kb:                      {kb_digest_for_this_component}
permitted_write_paths:   {literal paths owned by the work unit}
gates:                   {project_gate_command}
attempt:                 {n}
"""
)
```

Four details carry the design:

- **`permitted_write_paths`** defines the work unit’s write scope.
- **`upstream_packages`** gives the public API (`API.md`) and the in-memory fake, never the source.
  Components consume each other's public surface only.
- **`reference_package`** is the component built immediately before. It costs nothing extra and gives
  a worked example of house style. The main agent never writes a component itself — it orchestrates.
- **`acceptance_evidence` in the return must be real command output**, not a claim of success. Agents
  reporting done without running anything is the single best-documented failure mode in this space.

Return schema is in [subagents/README.md](./subagents/README.md). An empty `kb_applied` on a
component that had a KB digest means the prior work was ignored — re-run it.

#### The gate

Run [the configured gate](./output-templates/gate-report.md) against the foundation and every
component. Check its literal Git scope against the saved pre-task commit. Verify the owner's criterion-to-command mappings against the approved behavior and
run the exact commands before accepting the work. Record mappings and evidence alongside the spec.

Route failures to the owner with the failed command and its output. Allow two retries for
implementation failures. Pause for blocked tooling or configuration and rerun without spending
a retry. Save each attempt, commit passing work, and accept the commit in the run state
before dispatching the next unit.

### Phase 5 — Verify contract enforcement

Dispatch the **implementation verifier** against a stable candidate. Check the approved provider
and consumer behaviors, including the applicable generation, API/schema parity, and fake parity
checks. Route failures with evidence to the responsible owner and recheck the affected interfaces
before accepting the result.

### Phase 6 — Helm integration

```python
Agent(
    description="Build the Helm surface",
    prompt=f"""
Read and follow instructions from:
core/skills/rh-qs-implement/subagents/helm-integrator-prompt.md

spec_path:          .qs-factory/pipeline/implementation-spec.yaml
chart_components:   {components_with_delivery_chart}
rhoai_components:   {components_with_delivery_rhoai}
app_packages:       {built_application_packages_with_env_vars}
security_boundaries:{integration_patterns_security_boundaries}
kb:                 {kb_digests_for_chart_and_rhoai_components}
"""
)
```

Covers chart dependencies pinned to resolved versions, `values.yaml` wiring, app
Deployment/Service/Route templates, KServe InferenceServices for `delivery: rhoai`, migration and
seed Jobs, and Containerfiles. It replaces the template's placeholder
`chart/templates/test-model-access.yaml`.

Run the configured gate at the Helm stage, including `make helm-lint` and `make helm-template`. **No cluster contact, no `oc`, no `kubectl`.**

---

### Phase 7 — Verify, accept, and checkpoint

Dispatch the **implementation verifier** against the stable candidate to run the project gates
and criterion checks. It drafts the criterion updates, report and
[implementation manifest](./output-templates/implementation-manifest.md). Review the evidence,
route fixes to their owners, and have the verifier recheck the corrected candidate. Surface any
unverified criteria, material deviations and unresolved questions.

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
