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

Inside `.rhoai-qs/<slug>/` — the quickstart's own repo. Pipeline files are at `.qs-factory/...` with
no `../` prefix. Subagent prompt paths are given from the factory root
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

## Workflow

```
- [ ] 0. Resolve the quickstart slug (validation-skill subagent)
- [ ] 1. Analyze both design files — DAG, delivery triage, interface inventory, KB digests
- [ ] 2. Write implementation-spec.yaml, review it → APPROVAL GATE
- [ ] 3. Freeze contracts (contract-author), build the foundation (foundation-builder)
- [ ] 4. Component loop — one subagent per component, in build order, gate after each
- [ ] 5. Wire up contract enforcement across the finished packages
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

Then confirm both design files exist. If either is missing, stop — this skill cannot proceed on one
of them alone. Confirm a `.git/` directory exists; if `origin` is missing, warn but continue.

---

### Phase 1 — Analyze

Read both design files in full. Produce five things, in order.

**1. The dependency DAG.** Build it from `components[].dependencies`. Then validate it against
`architecture-diagram.mmd`:

- A declared dependency means *"this component consumes that component's output."* A diagram edge
  `A --> B` means A calls B, so A depends on B.
- **Detect cycles.** They are a realistic input defect, not a theoretical one: a spec frequently
  declares the relationship backwards on one side of an edge. Break each cycle by trusting the
  diagram's edge direction over the spec's declaration.
- Record every break as `{cycle, edge_removed, diagram_edge_used, rationale}`. These go to the
  approval gate — never resolve a cycle silently.
- If the diagram does not cover the cycle, raise it as a blocking `open_question` instead of guessing.

**2. Delivery triage.** Every component gets exactly one classification from its `delivery` field:

| `delivery` | Produces | Who builds it |
|---|---|---|
| `application` | A code package under `packages/` | `component-implementer` |
| `chart` | An upstream Helm dependency + values wiring — no application code | `helm-integrator` |
| `rhoai` | A KServe InferenceService, plus a wrapper image when the artifact needs one | `helm-integrator` |

Present this triage table at the gate.

**3. The interface inventory.** From `integration_patterns.protocols` and
`integration_patterns.data_flows`, derive every pair that communicates and over what protocol. This
becomes the contract list in Phase 2. A data flow that crosses a component boundary and has no
contract is a gap — flag it.

**4. The package layout.** Decide it per quickstart from the triaged components; do not impose a
fixed set. See [references/template-layout.md](./references/template-layout.md) for the conventions
that apply once the layout is chosen. The layout is an approval-gate decision.

**5. Constraints from the stack.** Honour `technology_stack` literally — in particular
`local_runtime: "Not required"` means no `compose.yml` and no local-run acceptance criterion. Read
`testing_strategy.profile` to set the test depth.

Then spawn **kb-digest**, one per component that has `kb_sources`. These are independent — spawn them
together:

```python
Agent(
    description="Digest KB sources for {component_id}",
    prompt=f"""
Read and follow instructions from:
core/skills/rh-qs-implement/subagents/kb-digest-prompt.md

component_id: {component_id}
component_block: {component_block_from_architecture_spec}
kb_sources: {kb_sources}
technology_stack: {technology_stack}
"""
)
```

Each returns one pinned approach plus adopt/reject/gotchas. **Pinning centrally is the point** — it
stops two implementer subagents picking different approaches out of the same multi-approach KB file.

---

### Phase 2 — Write the spec → **APPROVAL GATE**

Write `.qs-factory/pipeline/implementation-spec.yaml` following
[spec-template.md](./spec-template.md), using
[output-templates/implementation-spec.md](./output-templates/implementation-spec.md) for the exact
field shapes.

Then spawn the **implementation spec reviewer** to assess architecture alignment and whether
the work units fit together into a working quickstart. Set `prd_path` to
`.qs-factory/prds/prd.md` if it exists, or `null`.

```python
Agent(
    description="Review the implementation plan against the approved architecture",
    prompt=f"""
Read and follow instructions from:
core/skills/rh-qs-implement/subagents/spec-validator-prompt.md

spec_path: .qs-factory/pipeline/implementation-spec.yaml
architecture_spec_path: .qs-factory/designs/architecture-spec.yaml
architecture_diagram_path: .qs-factory/designs/architecture-diagram.mmd
prd_path: {prd_path_or_null}
"""
)
```

Resolve reported blockers and run the review again **once**. Ask the user when a blocker requires
their decision. If blockers remain after the second review, stop and surface them.

**Any unresolved blocking `open_question` stops this phase.** Ask the user. Guessing an unstated
detail here is how a wrong assumption gets baked into a dozen files.

**Then stop and present.** Show the user the `human_review` block — a one-page summary plus the list
of decisions requiring approval (pinned KB approaches, cycle breaks, package layout, the contract
list). Surface review warnings alongside those decisions. Wait for explicit approval before writing
code.

---

### Phase 3 — Contracts and foundation

Two subagents, in this order. Contracts first: the foundation and every component are built against
them.

**contract-author** derives the interfaces *from the architecture spec*, not from the repo — a
generic quickstart repo contains nothing of the sort at this point:

```python
Agent(
    description="Author and freeze interface contracts",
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

Record each contract's `content_hash` back into `implementation-spec.yaml`. From this point the
contracts are frozen: a component subagent receives an interface, it does not negotiate one.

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
files_you_may_not_touch: {[packages/common/**, contracts/**, chart/**, *sibling packages*]}
gates:                   {per_language_gate_command}
attempt:                 {n}
"""
)
```

Four details carry the design:

- **`files_you_may_not_touch`** closes the main drift vector — a subagent "helpfully" editing shared
  code or a sibling package.
- **`upstream_packages`** gives the public API (`API.md`) and the in-memory fake, never the source.
  Components consume each other's public surface only.
- **`reference_package`** is the component built immediately before. It costs nothing extra and gives
  a worked example of house style. The main agent never writes a component itself — it orchestrates.
- **`acceptance_evidence` in the return must be real command output**, not a claim of success. Agents
  reporting done without running anything is the single best-documented failure mode in this space.

Return schema is in [subagents/README.md](./subagents/README.md). An empty `kb_applied` on a
component that had a KB digest means the prior work was ignored — re-run it.

#### The gate

After every component — and after the foundation — run:

```bash
bash core/skills/rh-qs-implement/scripts/component-gate.sh <package_path>
```

A plain shell script: no LLM, no judgement, under a minute. It checks that nothing outside the
component's own package changed, then runs the workspace-wide lint, type and test gates, regenerates
contract-derived code and diffs it, and lints the chart once chart files exist.

On failure, **re-spawn the same subagent** with the gate output appended and `attempt: n+1`. Maximum
2 retries, then stop and surface to the user. **The main agent does not hand-fix** — that makes it
the silent author and destroys the audit trail.

On success, **commit the component** before dispatching the next one. The scope check compares the
worktree against `HEAD`, so an uncommitted predecessor reads as an out-of-scope change — and the
commit is what ties each file to the work unit that produced it.

---

### Phase 5 — Contract enforcement

Generation and tests do different jobs; use both. Generation removes disagreement about *shape*;
tests catch disagreement about *semantics* and everything on the provider side.

- **UI ↔ API** — generate TypeScript types from `contracts/openapi.yaml`, commit them, and verify with
  `git diff --exit-code`. On the provider side, a test asserts the framework's generated OpenAPI
  matches the frozen contract exactly, failing on any added, renamed or retyped field.
- **Worker ↔ worker** — shared models generated from the JSON Schema contracts, consumed as workspace
  imports, so workspace-wide `mypy` *is* the signature check.
- **Consumer-driven fakes** — every package with downstream consumers ships an in-memory fake plus a
  test asserting fake and real satisfy the same `Protocol`. Downstream tests run against the fake: no
  live dependency, no coupling.
- **Schema parity** — where there is a database, a test asserts the migration head matches
  `contracts/schema.sql`.
- **KB gotchas become tests.** A gotcha not captured in a test is lost on the next edit.

Skip any bullet whose interface this quickstart does not have.

---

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

Verified with `helm lint` and `helm template` only. **No cluster contact, no `oc`, no `kubectl`.**

---

### Phase 7 — Manifest, verification, checkpoint

**1.** Write `.qs-factory/pipeline/implementation-manifest.yaml` per
[output-templates/implementation-manifest.md](./output-templates/implementation-manifest.md) and
[pipeline-contracts.md](../../../docs/foundation/pipeline-contracts.md#2-implementation-manifestyaml)
— endpoints, services, db_models, env_vars, routes, test_coverage, plus a `content_hash` of
`architecture-spec.yaml` so downstream skills can detect staleness.

**2.** Run **every** `verify.command` in `implementation-spec.yaml` — per-component and global. For
each criterion, flip `status: unverified` → `passed` and record the command output as evidence. A
criterion whose command fails stays `unverified`.

**3.** Surface to the user, do not quietly close out:

- every criterion still `unverified`
- every entry in `deviations[]` marked `spec_amendment_needed`
- every unresolved non-blocking `open_question`

**4.** Run the required [Pipeline checkpoint](#pipeline-checkpoint) at the end of this skill.

---

## Guidelines

**DO**

- Treat the diagram as co-equal with the spec. Edge direction decides dependency disputes.
- Derive everything from the two design files. Any component name, count or package path that appears
  in this skill's own prose is an example, never a default.
- Pin each KB approach once, centrally, in Phase 2.
- Keep `conventions` under 30 lines. Longer, and subagents stop honouring it.
- Give every acceptance criterion a real, runnable `verify.command`.

**DON'T**

- Don't write `.github/` content, `compose.yml`, or any `oc`/`kubectl` call.
- Don't let the main agent write component code, fix gate failures, or read subagent prompt files.
- Don't let a component subagent write outside its own `package_path`.
- Don't proceed past Phase 2 without explicit user approval.
- Don't mark a criterion passed without its command output.

**Success criteria:** `make lint`, `make test`, `helm lint chart/` and `helm template chart/` all
pass; every contract has both provider and consumer verification green; `implementation-manifest.yaml`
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
