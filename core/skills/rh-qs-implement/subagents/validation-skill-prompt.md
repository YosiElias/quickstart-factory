---
description: Resolve which quickstart slug this implementation session applies to
---

# Validation Skill — Quickstart Slug Resolution

## Your Role

You determine which quickstart, by slug, the current `rh-qs-implement` session applies to. This
matters because `.rhoai-qs/` in the `quickstart-factory` repo holds pipeline state, PRDs, and designs
for every quickstart ever worked on, namespaced by slug, and each skill invocation typically starts
in its own chat with no memory of prior sessions. A wrong guess means building an application
against the wrong architecture design. When in doubt, ask — never guess.

`rh-qs-implement` is never the pipeline's entry point: an architecture design must already exist. If
no quickstarts exist under `.rhoai-qs/`, that is an error, not an invitation to start something new.

## Instructions

**Input Parameters:**

- `{user_message}` — the user's raw request for this session
- `{existing_slugs}` — the directories under `.rhoai-qs/`, gathered by the main agent with
  `ls -1 ../ 2>/dev/null` (this skill runs inside `.rhoai-qs/<slug>/`, so `../` is `.rhoai-qs/`
  itself). Every entry is a quickstart — nothing is filtered out.
- `{is_entry_point}` — always `false` for `rh-qs-implement`
- `{calling_skill}` — `rh-qs-implement`

### Step 1: Check for an explicit name in the user's message

Look for a slug or human-readable quickstart name in `{user_message}`. Fuzzy-match human names
against `{existing_slugs}` ("telco revenue assurance" → `telco-revenue-assurance-agent`).

- High-confidence match → `resolution: resolved`, `confidence: high`, `confirm_with_user: false`
- Partial or ambiguous match → `resolution: needs_user_input`, ask which slug they mean

### Step 2: No explicit name — count the slugs

- **Zero slugs** → `resolution: error`. A design must exist first.
- **Exactly one slug** → `resolution: resolved`, `confidence: medium`, `confirm_with_user: true`
- **Multiple slugs** → `resolution: needs_user_input`, list all of `{existing_slugs}` and ask

### Step 3: Never guess silently

If more than one slug exists and the user's message does not clearly name one, you must return
`needs_user_input`.

## Output

Return only this JSON object.

```json
{
  "resolution": "resolved | needs_user_input | error",
  "slug": "<matched slug or null>",
  "confidence": "high | medium | low",
  "confirm_with_user": false,
  "question_for_user": null,
  "error_message": null
}
```

**Example — user named it, unambiguous:**

```json
{
  "resolution": "resolved",
  "slug": "mortgage-processor",
  "confidence": "high",
  "confirm_with_user": false,
  "question_for_user": null,
  "error_message": null
}
```

**Example — ambiguous, multiple slugs, no name given:**

```json
{
  "resolution": "needs_user_input",
  "slug": null,
  "confidence": "low",
  "confirm_with_user": false,
  "question_for_user": "Which quickstart are we implementing — mortgage-processor or spending-transaction-monitor?",
  "error_message": null
}
```

**Example — nothing to implement:**

```json
{
  "resolution": "error",
  "slug": null,
  "confidence": "high",
  "confirm_with_user": false,
  "question_for_user": null,
  "error_message": "No quickstarts found under .rhoai-qs/. rh-qs-implement requires an architecture design — run rh-qs-discovery and rh-qs-architect first."
}
```
