# `implementation-spec.yaml` — schema

The contract between analysis and implementation. Written in Phase 2, approved by the user, then
treated as the single source of truth for every subagent in Phases 3-7.

Draft and review the spec in the run directory. The published spec goes to
`.qs-factory/pipeline/implementation-spec.yaml`.

This document defines the fields and what each means. For the literal file shape to emit, see
[output-templates/implementation-spec.md](./output-templates/implementation-spec.md).

## Why this shape

Three decisions, each answering a documented spec-driven-development failure mode.

**One spec file, plus real contract files.** Most SDD tooling splits requirements / design / tasks
into separate artifacts to stop the model jumping abstraction levels. That split already exists here,
*across skills*: `prd.md` is the requirements layer, `architecture-spec.yaml` the design layer, and
this file the tasks-and-contracts layer. Splitting again inside one skill would add a fourth level
for three concepts and another `content_hash` edge. The other benefit of multiple files — selective
reading — subagents already give for free: the main agent holds the whole spec, each implementer
receives only its own slice. Contracts are the exception and *are* separate files, because they are
consumed by code generators and test runners, not by a reader. One review surface also keeps the
Phase 2 gate actually reviewable.

**Every acceptance criterion carries both an EARS sentence and a runnable command.** EARS (one
trigger, one response) forces one criterion to equal one assertion — exactly the granularity a
command needs. But prose alone lets an agent declare work complete without running anything, so
every criterion also carries `verify.approach`, `status: unverified` by default, and
`evidence_required` demanding the real output. Gherkin is deliberately absent: without a
step-definition runtime it costs twice the tokens to say the same thing, so it belongs in the
generated test suite, not here.

**Contracts are pinned with more than a schema.** A schema says what a request looks like; it does
not say whether retrying it creates a second row. Each contract therefore carries five guarantees
plus exactly one owner and separate provider/consumer verification — because a consumer passing
against a fake proves nothing about the real provider.

---

## Fields

### Header

```yaml
spec_version: 1
quickstart_name: <from architecture-spec.yaml>
slug: <resolved slug>
skill: rh-qs-implement
created_at: <ISO 8601 UTC>
```

### `inputs`

Both design files, each with a `content_hash`. These are the staleness anchors: if either hash
changes after approval, the spec is stale and must be regenerated.

```yaml
inputs:
  - path: .qs-factory/designs/architecture-spec.yaml
    content_hash: "sha256:..."
  - path: .qs-factory/designs/architecture-diagram.mmd
    content_hash: "sha256:..."
```

### `scope`

| Key | Meaning |
|---|---|
| `in_scope` | What this run produces. Application packages, tests, contracts, the whole Helm surface. |
| `out_of_scope` | **Each line names the owning skill.** CI → `rh-qs-test-suite`; README/docs → `rh-qs-document`; any `oc`/`kubectl` → forbidden by the `rh-qs-secure` rule; cluster deploy → `rh-qs-debug-and-deploy`. |
| `open_questions` | `[{id, question, blocking, resolved_as}]`. Any `blocking: true` entry without `resolved_as` stops Phase 2. |

`out_of_scope` naming an owner is what stops a subagent "helpfully" filling the gap.

### `journeys`

Record each primary workflow and required demo from the design, testing strategy, PRD when
available, and approved decisions. Include at least one journey, even for a service with no UI.
These entries carry the original scenario through approval, contract review and deployment.

| Key | Meaning |
|---|---|
| `id` | Stable, unique journey ID. |
| `source` | Requirement, example or user decision that establishes the scenario. |
| `inputs` | List of actual user inputs and available starting state. Preserve example questions verbatim. Use `[]` if none. |
| `steps` | Ordered list of strings. Name the component, the source of each required input, the contract used where applicable, and the resulting data or state change. |
| `outcome` | Observable result and what makes it correct for the original inputs. |
| `criteria` | Nonempty list of component or global criterion IDs that check the required behavior. |

For example, when a user asks for the highest-ranked items, identify how the system finds and
ranks them before looking up their details. A test that supplies item IDs covers only the lookup.

### `conventions`

Keep the conventions under 30 lines. Give each worker the conventions relevant to its task. Use
the section for guidance beyond lint and type checks.

```yaml
conventions:
  python: |
    ...
  typescript: |
    ...
  errors: |
    ...
  config: |
    ...
  secrets: |
    ...
  forbidden_strings: [<literals that must never appear — placeholder names, real hosts, TODO markers>]
```

### `contracts`

One entry per interface that crosses a component boundary. Derived in Phase 1 from
`integration_patterns.protocols` and `.data_flows`.

```yaml
contracts:
  - id: <stable identifier>
    kind: openapi | json-schema | sql-ddl | typed-interface
    path: contracts/<file>
    content_hash: "sha256:..."     # filled in Phase 3 once the file exists
    owner: <exactly one component id>
    consumers: [<component ids>]
    guarantees:
      side_effects: <what calling it changes; is it idempotent>
      errors: <error codes and what each means>
      timeouts_retries: <timeout, retry policy, backoff>
      ordering: <ordering or concurrency guarantees, or "none">
      versioning: <how a breaking change is signalled>
    verification:
      provider: <command proving the real implementation matches>
      consumer: <command proving each consumer matches>
    change_policy: "owner-only; a consumer needing a change returns to the main agent"
```

Exactly one `owner`. Consumers get a read-only copy. The five `guarantees` exist because
`integration_patterns.protocols` says things like `"REST via KServe v2 inference protocol"` — a
design statement, not something two subagents can independently build against.

### `build_order`

A flat ordered list of `work_unit_id`s. Sequential by choice — there are no parallel waves.

```yaml
build_order:
  units: [<work_unit_id>, ...]
  cycle_breaks:
    - cycle: [<component>, <component>]
      edge_removed: "<component> -> <component>"
      diagram_edge_used: "<the literal .mmd line>"
      rationale: <why the diagram wins>
```

Ordering rule: topological, with `chart` and `rhoai` nodes contracted. Among ready nodes, build the
one with the most downstream dependents first so its public interface is available early.

### `components.<name>` — the work units

One work unit per component. Give the implementer its applicable requirements and criteria and the
path to the approved spec.

```yaml
components:
  <component-name>:
    work_unit_id: <id used in build_order>
    delivery: application | chart | rhoai
    type: <from architecture-spec.yaml>
    package_path: <packages/... for application; chart/ for chart and rhoai>
    role: <one line, from architecture-spec.yaml>

    depends_on: [<component ids>]
    owns_contracts: [<contract ids>]
    consumes_contracts: [<contract ids>]

    files_to_create:
      - path: <exact path>
        purpose: <one line>
    files_to_modify:
      - path: <exact path>
        changes: <what changes>

    env_vars:
      - name: <NAME>
        description: <one line>
        example: <value>

    references:                      # kb-digest output, one entry per KB source
      - kb_file: <path under knowledge-base/>
        pinned_approach: <the ONE approach chosen>
        source_repo: <url>
        source_ref: <commit or tag — never a branch>
        match_reason: <why this applies here>
        adopt: [<what to take>]
        reject: [<what not to take, and why>]
        gotchas: [<each one must become a test>]

    implementation_freedom: [<decisions the subagent may make alone>]
    constraints: [<decisions it may not>]

    acceptance_criteria:
      - id: <component>-ac-<n>
        statement: <EARS: "When <trigger>, the <system> shall <response>">
        verify:
          approach: <how the behavior will be checked>
          command: <exact command, attached when the check exists>
          expect: <exit 0 | specific output>
        evidence_required: <what the recorded output must show>
        status: unverified
```

`files_to_create` must give exact paths. Assign each path to one work unit so implementers have
a clear write scope.

`implementation_freedom` versus `constraints` is the answer to over-specification. Pin observable
behaviour and interfaces; name explicitly what the subagent decides for itself. Over-specifying
internals produces worse code and more deviations.

### Global `acceptance_criteria`

Same shape as the per-component ones. Covers the whole-repo gates: `make lint`, `make test`,
`make helm-lint`, `make helm-template`, and every contract's provider and consumer verification.

**Never include a local-run or `dev-smoke` criterion** — there is no local runtime.

### `human_review`

Keep this section to one page for the approval summary. Include links to the summary and the
reviewed spec under the skill's [Phase 2 completion rule](./SKILL.md#phases-12--plan-and-approve).

```yaml
human_review:
  summary: <what will be built, in a paragraph>
  decisions_requiring_approval:
    - decision: <what was decided>
      rationale: <why>
      reversible: true | false
  deferred: [<what was consciously left for a later skill or a later run>]
```

Irreversible decisions belong here first: pinned KB approaches, cycle breaks, the package layout,
and the contract list.

### `deviations`

Starts empty. Workers report deviations and the main agent records them.

```yaml
deviations:
  - work_unit_id: <id>
    expected: <what the spec said>
    actual: <what was done>
    reason: <why the spec could not be followed>
    spec_amendment_needed: true | false
```

This is the answer to frozen specs. When reality contradicts the spec, a subagent records it instead
of silently diverging. Phase 7 surfaces every `spec_amendment_needed: true` entry.

### Validation rules

Use `validation_rules` to record the substantive checks that apply to this plan. Cover
fidelity to the approved design, consistency of cross-component interfaces and data flows,
runtime wiring, and whether the planned verification exercises those behaviors. The Phase 2
reviewer assesses the full plan for material issues.

### `dependencies`

Upstream specs with `content_hash`, per repo convention — `architecture-spec.yaml`,
`architecture-diagram.mmd`, and `prd.md` if referenced.

---

## Deliberate departures from common SDD practice

- **No waves or `parallel_group`.** The build is sequential by choice. The rule behind waves survives
  in stronger form: every file path has exactly one owning work unit, period.
- **No prioritised P1/P2 user stories.** Those exist to ship an MVP incrementally; a quickstart is not
  valuable half-built.
- **No restated technology context.** It is already in `architecture-spec.technology_stack`, and
  restating it is a drift source.
- **No code snippets anywhere in the spec.** The real contract files and the KB digest carry that.
- **`content_hash` kept** — stronger staleness detection than the public frameworks ship.
