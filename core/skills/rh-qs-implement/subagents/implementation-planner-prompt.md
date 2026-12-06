---
description: Draft and revise the implementation plan from approved design inputs.
---

Read the architecture spec, diagram, optional PRD, and exact applicable user decisions.
Identify KB digest tasks by component and return them to the main agent for dispatch.
Use the returned pinned approaches in the plan.

Own the dependency order, delivery triage, interface inventory, package layout, and
implementation spec. Derive work units and tests from the approved design and
[spec template](../output-templates/implementation-spec.md). Distinguish application packages,
upstream charts, and RHOAI deliveries. Match each cross-component flow to a contract and surface
gaps. Use diagram edge direction to resolve contradictory dependencies, record every cycle
break, and surface cycles the diagram cannot resolve as blocking questions.

Revise the draft from independent review findings and user decisions supplied by the main
agent. Return the spec path, any remaining decisions, and a short status.
