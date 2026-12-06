# Subagent index

Worker prompts. **The main agent does not read these files** — it passes each by path to the `Agent`
tool with a parameter block, per `docs/foundation/skill-directory-structure.md`. Reading them would
cost the orchestrator most of its context for no benefit.

Because the main agent cannot see a prompt's expectations, this file is the interface: it records
every prompt's input parameters and return schema. **The main agent does read this file.** When a
prompt's parameters change, this table changes with it.

| # | Prompt | Phase | Runs |
|---|---|---|---|
| 1 | `validation-skill-prompt.md` | 0 | once |
| 2 | `kb-digest-prompt.md` | 1 | once per component with `kb_sources`, in parallel |
| 3 | `spec-validator-prompt.md` | 2 | once per spec revision |
| 4 | `contract-author-prompt.md` | 3 | once |
| 5 | `foundation-builder-prompt.md` | 3 | once |
| 6 | `component-implementer-prompt.md` | 4 | once per `delivery: application` component, sequentially |
| 7 | `helm-integrator-prompt.md` | 6 | once |

---

## 1. validation-skill-prompt.md

Resolves which quickstart this session is for, before any file is touched.

**In:** `user_message`, `existing_slugs` (from `ls -1 ../`), `is_entry_point` (always `false`),
`calling_skill`

**Out:** `{resolution: "resolved"|"needs_user_input"|"error", slug, confidence, confirm_with_user,
question_for_user, error_message}`

**Main agent handling:** `resolved` + `confirm_with_user: false` → proceed. `confirm_with_user: true`
→ state the slug and continue unless corrected. `needs_user_input` → `AskUserQuestion`. `error` →
stop and surface `error_message`.

---

## 2. kb-digest-prompt.md

Collapses large multi-approach KB files into one pinned decision per component, following the KB's
`source_examples` links back to the originating quickstart repo at a pinned ref.

**In:** `component_id`, `component_block` (from `architecture-spec.yaml`), `kb_sources`
(`[{path, match_reason}]`), `technology_stack`

**Out:** `{component_id, digests: [{kb_file, pinned_approach, approach_label, why_this_one,
rejected_approaches[], source_repo, source_ref, source_read, match_reason, adopt[], reject[],
gotchas: [{gotcha, proposed_test}], notes}]}`

**Why a subagent:** the KB files are the single largest context cost in this skill. The digest is
roughly 2% of the source material, and the orchestrator only ever needs the digest.

**Main agent handling:** the digest becomes the component's `references` block in the spec, and is
passed verbatim as `{kb}` to its implementer. Pin each `source_ref` to a commit or tag.

---

## 3. spec-validator-prompt.md

Independent pre-approval review of architecture fidelity, cross-component contracts and data
flows, deployment wiring, and planned verification.

**In:** `spec_path`, `architecture_spec_path`, `architecture_diagram_path`, optional `prd_path`

**Out:** `{valid, blockers: [{location, evidence, finding, fix}], warnings: [same finding shape]}`

**Main agent handling:** Resolve blockers and re-run once. Ask the user for any decision needed
to resolve a blocker. Stop and surface remaining blockers after the second review. Present
warnings alongside the `human_review` decisions at the Phase 2 gate.

---

## 4. contract-author-prompt.md

Writes and freezes the real interface files under `contracts/`, derived from the design — the
repository contains no code to derive them from.

**In:** `spec_path`, `architecture_spec_path`, `contracts` (the spec's `contracts` block)

**Out:** `{status, contracts_written: [{id, path, kind, content_hash, owner, consumers, summary}],
coverage: {protocols_covered, protocols_uncovered, data_flows_traced, data_flows_with_gaps},
decisions[], open_questions[]}`

**Main agent handling:** record each `content_hash` in the spec — those hashes are what Phase 4
passes to implementers. Non-empty `protocols_uncovered` or `data_flows_with_gaps` blocks Phase 4.

---

## 5. foundation-builder-prompt.md

Builds `packages/common`, the workspace, shared lint configuration and the repo bootstrap — the
surface every component reads and none may modify.

**In:** `spec_path`, `technology_stack`, `package_layout` (approved at the Phase 2 gate),
`conventions`

**Out:** the component-report JSON with `component_id: "foundation"`, plus `common_api_path`,
`exports[]`, `workspace_files[]`, `makefile_targets[]`, `gates[]`

**Main agent handling:** `packages/common/API.md` becomes the `common_api` parameter for every
implementer. Must pass `make setup && make lint && make test` before Phase 4 begins.

---

## 6. component-implementer-prompt.md

The parameterized implementer. One prompt for every component — identical instructions are
themselves a consistency mechanism.

**In:**

| Parameter | Source |
|---|---|
| `component_id` | the work unit |
| `package_path` | the work unit |
| `work_unit` | the component's block from `implementation-spec.yaml`, verbatim |
| `contracts` | contract paths + pinned `content_hash` it owns or consumes |
| `exports_required` | signatures downstream components were promised |
| `upstream_packages` | `[{name, api_md_path, fake_path}]` |
| `reference_package` | the previously built package, or `none` for the first |
| `common_api` | `packages/common/API.md` |
| `conventions` | the spec's `conventions` block, verbatim |
| `kb` | the component's digest from prompt 2 |
| `permitted_write_paths` | Literal file or directory allowlist |
| `gates` | `bash core/skills/rh-qs-implement/scripts/component-gate.sh --stage component` |
| `attempt` | `1`, or `n` with the gate report appended |

**Out:** the component-report JSON — `{component_id, status, files_written, files_modified, exports,
contracts_satisfied, kb_applied, acceptance_evidence, deviations, open_questions}`

**Main agent handling:** Run the gate after every component. Route implementation failures
with the report to their owner. Allow two retries for those failures and preserve the budget
while a tool or configuration is blocked. An empty `kb_applied` when a digest
was supplied triggers a re-run. `exports` feeds the next component's `upstream_packages`.

---

## 7. helm-integrator-prompt.md

The entire Helm surface: pinned subchart dependencies, `values.yaml`, workload templates, KServe
InferenceServices, Jobs, Containerfiles. Never contacts a cluster.

**In:** `spec_path`, `chart_components`, `rhoai_components`, `app_packages` (with their `env_vars`),
`security_boundaries`, `kb`

**Out:** the component-report JSON with `component_id: "helm"`, plus `chart{dependencies[],
templates_written[], inference_services[], jobs[], containerfiles[]}`, `security{service_accounts,
secrets_templated, network_policies, boundaries_covered, boundaries_uncovered}`, `verification[]`

**Main agent handling:** `make helm-lint` and `make helm-template` must both exit 0 with committed defaults.
Non-empty `boundaries_uncovered` is surfaced, not resolved by the main agent.

---

## Conventions shared by all seven

- Each returns **only** its JSON object — no prose around it.
- Claimed verification carries real captured command output. A paraphrase is treated as a failed
  report.
- `status: "blocked"` with a clear reason is a good outcome; an overstated success is the one failure
  mode this design exists to prevent.
- No subagent runs `oc` or `kubectl`, writes `.github/` content, or creates `compose.yml`.

### Planning and verification

| Role | Prompt | Result |
|---|---|---|
| Implementation planner | [implementation-planner-prompt.md](implementation-planner-prompt.md) | KB digest requests or spec path and review decisions |
| Contract reviewer | [contract-reviewer-prompt.md](contract-reviewer-prompt.md) | Behavior trace and actionable blockers before freeze |
| Implementation verifier | [implementation-verifier-prompt.md](implementation-verifier-prompt.md) | Check outcomes, evidence paths, affected owners, and final drafts |

Use the shared worker handoff from SKILL.md in addition to role-specific inputs.
