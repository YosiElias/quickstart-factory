# Subagent index

Worker prompts. **The main agent does not read these files** — it passes each by path to the `Agent`
tool with a parameter block, per `docs/foundation/skill-directory-structure.md`. Reading them would
cost the orchestrator most of its context for no benefit.

This file records each prompt's inputs and saved artifact schema. Include the
[shared handoff](../SKILL.md#worker-handoff) in every dispatch with the applicable inputs, the
worker's assigned artifact paths, and the delegation guidance.

| # | Prompt | Phase | Runs |
|---|---|---|---|
| 1 | `validation-skill-prompt.md` | 0 | once |
| 2 | `kb-digest-prompt.md` | 1 | once per component with `kb_sources`, in parallel |
| 3 | `spec-validator-prompt.md` | 2 | initial review and rechecks of material revisions |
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

**Saved digest:** `{component_id, digests: [{kb_file, pinned_approach, approach_label, why_this_one,
rejected_approaches[], source_repo, source_ref, source_read, match_reason, adopt[], reject[],
gotchas: [{gotcha, proposed_test}], notes}]}`

**Main agent handling:** give the planner the digest paths by component so it can record the pinned
references in the spec. Give each implementer only the paths for its unit. Pin each `source_ref`
to a commit or tag.

---

## 3. spec-validator-prompt.md

Independent pre-approval review of architecture fidelity, cross-component contracts and data
flows, deployment wiring, and planned verification.

**In:** `spec_path`, `architecture_spec_path`, `architecture_diagram_path`, `prd_path` when available,
and applicable user decisions.
For rechecks, also supply the previous reviewed spec and review report paths.

**Saved review:** `{valid, blockers: [{id, location, evidence, finding, fix}], warnings: [same finding
shape], resolved: [{id, finding, disposition, evidence}]}`

**Main agent handling:** Send corrections to the planner and use independent rechecks and recorded
findings to determine readiness under [Phases 1–2](../SKILL.md#phases-12--plan-and-approve).

---

## 4. contract-author-prompt.md

Writes and freezes the real interface files under `contracts/`, derived from the design — the
repository contains no code to derive them from.

**In:** `spec_path`, `architecture_spec_path`, `contracts` (the spec's `contracts` block)

**Saved report:** `{status, contracts_written: [{id, path, kind, content_hash, owner, consumers, summary}],
coverage: {protocols_covered, protocols_uncovered, data_flows_traced, data_flows_with_gaps},
decisions[], open_questions[]}`

**Main agent handling:** send the concrete artifacts through independent contract review before
freezing their hashes. Non-empty `protocols_uncovered` or `data_flows_with_gaps` blocks Phase 4.

---

## 5. foundation-builder-prompt.md

Builds `packages/common`, the workspace, shared lint configuration and the repo bootstrap — the
surface every component reads and none may modify.

**In:** `spec_path`, `technology_stack`, `package_layout` (approved at the Phase 2 gate),
`conventions`

**Saved report:** the component-report JSON with `component_id: "foundation"`, plus `common_api_path`,
`exports[]`, `workspace_files[]`, `makefile_targets[]`, `gates[]`

**Main agent handling:** `packages/common/API.md` becomes the `common_api` parameter for every
implementer. Require the foundation gate and validation evidence for any applicable new or
materially changed critical checks before Phase 4 begins.

---

## 6. component-implementer-prompt.md

The parameterized implementer. One prompt for every component — identical instructions are
themselves a consistency mechanism.

**In:**

| Parameter | Source |
|---|---|
| `component_id` | the work unit |
| `package_path` | the work unit |
| `work_unit` | relevant requirements, journey steps and criteria from the approved implementation spec |
| `contracts` | contract paths + pinned `content_hash` it owns or consumes |
| `exports_required` | signatures downstream components were promised |
| `upstream_packages` | `[{name, api_md_path, fake_path}]` |
| `common_api` | `packages/common/API.md` |
| `conventions` | conventions relevant to this work unit |
| `kb_digest_path` | the component's saved digest from prompt 2, if applicable |
| `permitted_write_paths` | Literal file or directory allowlist |
| `gates` | `bash <absolute factory skill path>/scripts/component-gate.sh --stage component`, run from the candidate |
| `prior_gate_report_path` | path to the failure evidence when fixing a failed gate |

**Saved report:** the component-report JSON — `{component_id, status, files_written, files_modified, exports,
contracts_satisfied, kb_applied, acceptance_evidence, deviations, open_questions}`

**Main agent handling:** Run and validate affected checks under [the gate](../SKILL.md#the-gate).
Route failures with the evidence path. `exports` feeds the next component's `upstream_packages`.

---

## 7. helm-integrator-prompt.md

The entire Helm surface: pinned subchart dependencies, `values.yaml`, workload templates, KServe
InferenceServices, Jobs, Containerfiles. Never contacts a cluster.

**In:** `spec_path`, `chart_components`, `rhoai_components`, `app_packages` (with their `env_vars`),
`security_boundaries`, `kb_digest_paths`

**Saved report:** the component-report JSON with `component_id: "helm"`, plus `chart{dependencies[],
templates_written[], inference_services[], jobs[], containerfiles[]}`, `security{service_accounts,
secrets_templated, network_policies, boundaries_covered, boundaries_uncovered}`, `verification[]`

**Main agent handling:** `make helm-lint` and `make helm-template` must both exit 0 with committed
defaults. Validate new or materially changed critical checks. Surface any uncovered boundaries.

---

## Shared worker result

Except for slug resolution, save detailed results and command output at the assigned run paths. Use
the same short JSON response for every worker, including a worker's own subagents.

```json
{"status": "complete", "artifacts": ["<report or output path>"], "blockers": [], "decisions_needed": []}
```

Use `complete` when the assigned output is available. Gate outcomes belong in the report. Use
`blocked` when required input, tooling, or an artifact write is unavailable, or a failed check has
no distinct fix to attempt. Give the reason and keep actual command output in the saved report or
linked logs. The agent who dispatched the work checks the relevant evidence before relying on it.

### Planning and verification

| Role | Prompt | Result |
|---|---|---|
| Implementation planner | [implementation-planner-prompt.md](implementation-planner-prompt.md) | Assigned KB task list or implementation spec, plus decisions |
| Contract reviewer | [contract-reviewer-prompt.md](contract-reviewer-prompt.md) | Behavior trace and actionable blockers before freeze |
| Implementation verifier | [implementation-verifier-prompt.md](implementation-verifier-prompt.md) | Check outcomes, evidence paths, affected owners, and final drafts |

Use the shared worker handoff from SKILL.md in addition to role-specific inputs.
