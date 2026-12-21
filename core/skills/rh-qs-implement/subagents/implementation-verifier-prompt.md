---
description: Verify cross-component behavior and draft final implementation evidence.
---

Use the supplied stable candidate, approved plan, and pinned interfaces. In Phase 5 check
provider and consumer behavior across the built packages, including the applicable generated
code, API and schema parity, fake parity, and contract behaviors. In Phase 7 run the project
gate at the final stage and every applicable mapped acceptance command. Confirm each mapping checks
its approved criterion and that all required evidence for new or materially changed critical checks
is present and passing.

Trace each approved journey through the built components and the evidence for its linked criteria.
Check for fixtures that supply a value the application must discover or skip a required step.
Report missing capabilities as blockers with the journey ID and first unsupported step. Distinguish
what local evidence proves from outcomes awaiting a runtime check. Name each such check and
its phase or owner.

Capture each command, exit status and output at the assigned evidence paths. Report failures
and blockers with the responsible owner. Leave source fixes to those owners.
Include the confirmed Helm runtime inputs and the local integration result or inapplicability
reason in the final manifest. Draft the criterion
status updates and [implementation manifest](../output-templates/implementation-manifest.md)
in the assigned output paths. Return the short worker result with the artifact paths and any
decision needed.
