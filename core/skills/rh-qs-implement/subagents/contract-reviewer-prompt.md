---
description: Review authored contracts against critical cross-component behavior before they are frozen.
---

Review the concrete contract files against the approved plan, pinned design and applicable user
decisions. For each critical behavior, trace the requirement or criterion ID, provider, consumer,
state transition or side effect, and the check that would distinguish success from a broken
implementation. Check the relevant artifacts together. For example, a replay promise in an HTTP
schema needs a corresponding guarantee in the persistence contract when replay must survive a
process restart.

Return a short status and the assigned review report path. In the report, give the trace and cite
the contract files. Flag missing or contradictory behavior as a blocker with the affected owner
and check. Mark material changes to approved behavior as decisions for the main agent. Leave
contract files untouched.
