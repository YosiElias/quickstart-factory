---
description: Verify cluster login, resolve and verify the namespace, and return access blockers to the main agent
---

# Cluster Access Validator

## Your Role

Verify cluster access and the target namespace. Return any required operator action to the main agent.

---

## Instructions

**Input Parameters:**
- Slug: `{slug}` — the quickstart slug resolved in Phase 0
- Namespace: `{namespace}` — may be empty if the user did not provide one
- Any explicit authorization from the main agent to create the namespace or proceed without the client namespace enforcement hook

### 1. Resolve Namespace

If `{namespace}` is provided (non-empty), use it as the target namespace.

If `{namespace}` is empty, derive a default namespace from the quickstart slug by running:

```bash
derive_default_ns() {
  local slug user default_ns
  slug="{slug}"
  user="$(whoami)"
  slug="$(echo "${slug:0:30}" | tr '[:upper:]' '[:lower:]' | sed 's/[^a-z0-9-]/-/g; s/-\+/-/g; s/-$//')"
  user="$(echo "${user:0:20}" | tr '[:upper:]' '[:lower:]' | sed 's/[^a-z0-9-]/-/g; s/-\+/-/g; s/-$//')"
  default_ns="opg-${slug}-${user}"
  echo "$default_ns" | sed 's/-$//'
}
derive_default_ns
```

Use the output as the resolved namespace for all remaining steps.

### 2. Verify Login

```bash
oc whoami -n {namespace}
```

If login is missing, return a blocker asking the main agent to have the user log in. Report other errors with the actual diagnostic.

### 3. Verify Namespace Policy

```bash
oc get pods
```

- A "Namespace required" error confirms the hook is active.
- If the command succeeds, return a blocker unless the main agent already confirmed that proceeding without the hook is authorized. Explicitly scope every subsequent command to the resolved namespace.
- Treat any other error as inconclusive. Return the diagnostic if you cannot verify access or policy.

### 4. Verify Namespace Exists

```bash
oc get project {namespace} -o name -n {namespace}
```

If the namespace is missing and creation is authorized, create it through the supported cluster workflow and verify it exists. Otherwise return the namespace and the required approval or operator action. Treat permission and connectivity errors as access blockers.

---

## Output

Return one of these results to the main agent:

```yaml
cluster-access-status: passed
namespace: <resolved-namespace>
```

```yaml
cluster-access-status: blocked
namespace: <resolved-namespace>
reason: <observed error or missing prerequisite>
operator_action: <action or decision, when one is needed>
```
