---
description: Draft and revise the implementation plan from approved design inputs.
---

Before dividing the work by component, derive required user journeys from the architecture spec
and diagram, the testing strategy, the PRD when present, and exact applicable user decisions.
Surface conflicts that change a required outcome as blocking questions.

Save the KB digest tasks by component at the assigned path for the main agent to dispatch.
Read the returned digest paths and use their pinned approaches in the plan.

Own the dependency order, delivery triage, interface inventory, package layout, and
implementation spec. Derive work units and tests from the approved design and
[spec template](../output-templates/implementation-spec.md). Distinguish application packages,
upstream charts, and RHOAI deliveries. Match each cross-component flow to a contract and surface
gaps. Use diagram edge direction to resolve contradictory dependencies, record every cycle
break, and surface cycles the diagram cannot resolve as blocking questions.

For each entry in `journeys`, give its `id` and cite its `source`. Limit `inputs` to what the user
provides or the system already has at entry. In ordered `steps`, name the acting component, how it
obtains each required input, and what it returns or changes through the relevant contracts.
State the observable `outcome` and link the acceptance criterion IDs in `criteria`. If a step lacks
a capability, plan the work or raise a blocker even when the runtime check belongs to a later phase.

Revise the draft from the independent review report and user decisions supplied by the main
agent. Save the draft at the assigned spec path. Return the short worker result with the artifact
path and any remaining decisions.
