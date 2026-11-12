# Pre-build checklist

Run during Phase 1–2, before the approval gate. These are the questions whose answers are expensive
to change once a dozen files exist. An item that cannot be answered from
`architecture-spec.yaml` + `architecture-diagram.mmd` becomes an `open_question` in the spec — it is
not a thing to guess.

## Scope

- [ ] One primary user journey traced end to end through `integration_patterns.data_flows`
- [ ] `out_of_scope` lists each excluded item **with the skill that owns it**
- [ ] Success is defined as: `make lint`, `make test`, `helm lint`, `helm template` and the contract
      tests all pass. There is no local runtime and no "demo works locally" criterion.

## Components

Every component in the architecture spec is triaged by `delivery`:

| `delivery` | Produces | Built by |
|---|---|---|
| `application` | A package under `packages/` | one `component-implementer` |
| `chart` | A pinned Helm dependency + `values.yaml` wiring — no code | `helm-integrator` |
| `rhoai` | A KServe InferenceService, plus a wrapper image if the artifact needs one | `helm-integrator` |

- [ ] Every component appears in exactly one row of the triage table
- [ ] Every `delivery: application` component has exactly one work unit
- [ ] A component dropped from the build has a recorded reason

## Dependency graph

- [ ] DAG built from `components[].dependencies`
- [ ] Cycles detected, and each break recorded with the literal `architecture-diagram.mmd` edge that
      resolved it. Cycles are a realistic input defect, not a reason to stop.
- [ ] Topological order valid; among ready nodes, the one with the most downstream dependents is
      built first so the most-imitated package lands early

## Interfaces

- [ ] Every pair in `integration_patterns.protocols` is covered by a contract
- [ ] Every contract has exactly one owner
- [ ] Every data flow traces end to end with no undefined hop
- [ ] Error envelope and error-code table derived from the design's failure modes
- [ ] Each contract states its five guarantees: side effects, errors, timeouts/retries, ordering,
      versioning

## OpenShift AI alignment

- [ ] Inference approach named — in-cluster KServe, an `llm-service` subchart, or an external endpoint
- [ ] KServe deployment mode decided; `RawDeployment` unless the design calls for Knative
- [ ] GPU need stated, or explicitly CPU-only
- [ ] Every chart dependency pinned to a resolved version — no `TBD`, no range, no `latest`
- [ ] Object storage chosen from what the design specifies; there is no default
- [ ] No fabricated "tested on OpenShift AI x.y" claim — that belongs to `rh-qs-document`, after a
      real deploy

## Security and data

- [ ] No real PII or licensed data in sample datasets
- [ ] Secrets only via env vars, Helm values with empty committed defaults, and OpenShift Secrets
- [ ] Auth model decided — cluster SSO, API key, or an open demo with a stated warning
- [ ] A dedicated ServiceAccount per workload; no `cluster-admin`
- [ ] Every `integration_patterns.security_boundaries` entry maps to something in the chart

## Deliverable quality

- [ ] A vertical slice works before secondary features are added
- [ ] Every acceptance criterion carries a runnable `verify.command` — nothing saying "manual review"
- [ ] Every KB gotcha has a corresponding test
- [ ] No path appears in more than one work unit
- [ ] Template placeholders (`my-quickstart`, `CONTRIBUTOR_NAME`, `ai-quickstart-template`) all gone

## Handoff

- [ ] `implementation-manifest.yaml` written, with real test counts and real command output
- [ ] Unverified criteria and `spec_amendment_needed` deviations surfaced, not quietly closed
- [ ] Implementation stable enough for `rh-qs-document`; diagrams planned under `docs/images/`
