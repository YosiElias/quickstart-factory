#!/usr/bin/env bash
#
# component-gate.sh — the mechanical gate run after every component subagent returns.
#
# No LLM, no judgement, target under 60 seconds. Prints a fixed-shape report to stdout and exits
# non-zero if any check failed. On failure the report is appended verbatim to the retry prompt.
#
#   Usage:  bash component-gate.sh <package_path> [attempt] [--baseline <git-ref>]
#   Run from: the quickstart repository root (NOT the factory repo).
#
#   Contract: the worktree was clean when the subagent started. The main agent commits after each
#   passing gate — otherwise the previous component's files look like out-of-scope changes.
#
# Exit codes: 0 all checks passed or skipped · 1 one or more checks failed · 2 bad invocation
#
set -uo pipefail

PACKAGE_PATH="${1:-}"
ATTEMPT="${2:-1}"
BASELINE="HEAD"
[[ "${3:-}" == "--baseline" ]] && BASELINE="${4:-HEAD}"

if [[ -z "$PACKAGE_PATH" ]]; then
  echo "usage: component-gate.sh <package_path> [attempt] [--baseline <git-ref>]" >&2
  exit 2
fi
PACKAGE_PATH="${PACKAGE_PATH%/}"

if ! git rev-parse --show-toplevel >/dev/null 2>&1; then
  echo "component-gate: not inside a git repository — run from the quickstart repo root" >&2
  exit 2
fi
cd "$(git rev-parse --show-toplevel)" || exit 2

if [[ ! -d "$PACKAGE_PATH" ]]; then
  echo "component-gate: '$PACKAGE_PATH' does not exist in $(pwd)" >&2
  exit 2
fi

DETAIL="$(mktemp)"
trap 'rm -f "$DETAIL"' EXIT
STATUS_LINES=()
FAILED=0
TOTAL=0
RUN="timeout 300"
command -v timeout >/dev/null 2>&1 || RUN=""

count_matches() { # count_matches <pattern>  — stdin; never fails, always prints a number
  grep -cE "$1" || true
}

record() { # record <PASS|FAIL|SKIP> <name> <summary>
  TOTAL=$((TOTAL + 1))
  [[ "$1" == "FAIL" ]] && FAILED=$((FAILED + 1))
  STATUS_LINES+=("$(printf '[%s] %-13s %s' "$1" "$2" "$3")")
}

detail() { # detail <name> <<< output
  { echo; echo "--- $1 ---"; cat; } >>"$DETAIL"
}

# Resolve a Python tool through the project venv, then uv, then PATH. Empty means unavailable.
py_tool() {
  if [[ -x ".venv/bin/$1" ]]; then echo ".venv/bin/$1"
  elif command -v uv >/dev/null 2>&1; then echo "uv run --quiet $1"
  elif command -v "$1" >/dev/null 2>&1; then echo "$1"
  fi
}

has_python=false
has_node=false
[[ -f pyproject.toml ]] && has_python=true
{ [[ -f pnpm-workspace.yaml ]] || [[ -f package.json ]]; } && has_node=true

echo "=== component-gate: $PACKAGE_PATH (attempt $ATTEMPT) ==="
echo

# ---------------------------------------------------------------------------
# 1. scope — the single highest-value check
# ---------------------------------------------------------------------------
# Paths the component is allowed to touch beyond its own package. Lockfiles change legitimately
# when a dependency is added; .qs-factory/ is factory bookkeeping, not application code.
allowed_outside='^(uv\.lock|pnpm-lock\.yaml|package-lock\.json|\.qs-factory/)'
# The Helm work unit owns chart/ and may add a Containerfile to any application package.
if [[ "$PACKAGE_PATH" == "chart" ]]; then
  allowed_outside="${allowed_outside}|^packages/[^/]+/Containerfile$|^packages/[^/]+/nginx\.conf$"
fi

stray="$(git status --porcelain --untracked-files=all 2>/dev/null \
  | awk '{ $1=""; sub(/^ +/, ""); print }' \
  | sed 's/^.* -> //' \
  | grep -vE "^${PACKAGE_PATH}/" \
  | grep -vE "$allowed_outside" || true)"

if [[ -n "$stray" ]]; then
  count="$(echo "$stray" | wc -l | tr -d ' ')"
  record FAIL scope "$count path(s) changed outside $PACKAGE_PATH"
  {
    echo "$stray"
    echo
    echo "These paths are outside the component's package and must be reverted before retrying."
    echo "Retrying on top of a scope violation bakes it in."
  } | detail scope
else
  record PASS scope "no changes outside $PACKAGE_PATH"
fi

# ---------------------------------------------------------------------------
# 2. ruff / ruff-format — workspace-wide
# ---------------------------------------------------------------------------
if $has_python; then
  RUFF="$(py_tool ruff)"
  if [[ -n "$RUFF" ]]; then
    out="$($RUN $RUFF check . 2>&1)"
    if [[ $? -eq 0 ]]; then
      record PASS ruff "0 issues"
    else
      record FAIL ruff "$(echo "$out" | count_matches '^[^ ].*:[0-9]+:[0-9]+:') issue(s)"
      echo "$out" | detail ruff
    fi

    out="$($RUN $RUFF format --check . 2>&1)"
    if [[ $? -eq 0 ]]; then
      record PASS ruff-format "formatted"
    else
      record FAIL ruff-format "reformatting needed"
      echo "$out" | detail ruff-format
    fi
  else
    record SKIP ruff "ruff not available"
    record SKIP ruff-format "ruff not available"
  fi
else
  record SKIP ruff "no Python in this workspace"
  record SKIP ruff-format "no Python in this workspace"
fi

# ---------------------------------------------------------------------------
# 3. mypy — workspace-wide, deliberately. A per-package run would pass while component N
#    silently broke component N-2.
# ---------------------------------------------------------------------------
if $has_python; then
  MYPY="$(py_tool mypy)"
  if [[ -n "$MYPY" ]]; then
    out="$($RUN $MYPY packages/ 2>&1)"
    if [[ $? -eq 0 ]]; then
      record PASS mypy "no type errors"
    else
      record FAIL mypy "$(echo "$out" | count_matches ': error:') error(s)"
      echo "$out" | detail mypy
    fi
  else
    record SKIP mypy "mypy not available"
  fi
else
  record SKIP mypy "no Python in this workspace"
fi

# ---------------------------------------------------------------------------
# 4. tsc — workspace-wide
# ---------------------------------------------------------------------------
if $has_node && [[ -d node_modules ]] && command -v pnpm >/dev/null 2>&1; then
  out="$($RUN pnpm -r --if-present exec tsc --noEmit 2>&1)"
  if [[ $? -eq 0 ]]; then
    record PASS tsc "no type errors"
  else
    record FAIL tsc "$(echo "$out" | count_matches 'error TS[0-9]+') error(s)"
    echo "$out" | detail tsc
  fi
elif $has_node; then
  record SKIP tsc "dependencies not installed"
else
  record SKIP tsc "no TypeScript in this workspace"
fi

# ---------------------------------------------------------------------------
# 5. tests — workspace-wide
# ---------------------------------------------------------------------------
if $has_python; then
  PYTEST="$(py_tool pytest)"
  if [[ -n "$PYTEST" ]]; then
    out="$($RUN $PYTEST -q 2>&1)"
    code=$?
    summary="$(echo "$out" | tail -n 3 | grep -E 'passed|failed|error|no tests' | tail -n 1)"
    if [[ $code -eq 0 ]]; then
      record PASS pytest "${summary:-passed}"
    else
      record FAIL pytest "${summary:-exit $code}"
      echo "$out" | tail -n 60 | detail pytest
    fi
  else
    record SKIP pytest "pytest not available"
  fi
else
  record SKIP pytest "no Python in this workspace"
fi

if $has_node && [[ -d node_modules ]] && command -v pnpm >/dev/null 2>&1; then
  out="$($RUN pnpm -r --if-present run test 2>&1)"
  if [[ $? -eq 0 ]]; then
    record PASS vitest "passed"
  else
    record FAIL vitest "failing tests"
    echo "$out" | tail -n 60 | detail vitest
  fi
elif $has_node; then
  record SKIP vitest "dependencies not installed"
else
  record SKIP vitest "no JavaScript tests in this workspace"
fi

# ---------------------------------------------------------------------------
# 6. generated — committed generated code must still match the frozen contracts.
#    `git diff` cannot be used here: the component's own work is uncommitted too. Instead,
#    snapshot every non-ignored file, regenerate, and compare.
# ---------------------------------------------------------------------------
if [[ -d contracts ]] && [[ -f Makefile ]] && grep -qE '^generate:' Makefile; then
  before="$(git ls-files -co --exclude-standard | sort | xargs -r sha256sum 2>/dev/null)"
  gen_out="$($RUN make generate 2>&1)"
  gen_code=$?
  after="$(git ls-files -co --exclude-standard | sort | xargs -r sha256sum 2>/dev/null)"
  if [[ $gen_code -ne 0 ]]; then
    record FAIL generated "make generate failed"
    echo "$gen_out" | tail -n 40 | detail generated
  elif [[ "$before" == "$after" ]]; then
    record PASS generated "contract-derived code matches"
  else
    record FAIL generated "regenerated output differs from what is committed"
    {
      diff <(echo "$before") <(echo "$after") | grep -E '^[<>]' | awk '{print $NF}' | sort -u
      echo
      echo "Committed generated code has drifted from contracts/. Commit the regenerated files."
    } | detail generated
  fi
else
  record SKIP generated "no generate target or no contracts/"
fi

# ---------------------------------------------------------------------------
# 7. helm — skipped until the chart has real templates (Phase 6)
# ---------------------------------------------------------------------------
tmpl_count=0
[[ -d chart/templates ]] && tmpl_count="$(find chart/templates -name '*.yaml' ! -name 'test-model-access.yaml' | wc -l | tr -d ' ')"
if [[ "$tmpl_count" -gt 0 ]] && command -v helm >/dev/null 2>&1; then
  lint_out="$($RUN helm lint chart/ 2>&1)"; lint_code=$?
  tmpl_out="$($RUN helm template chart/ 2>&1 1>/dev/null)"; tmpl_code=$?
  if [[ $lint_code -eq 0 && $tmpl_code -eq 0 ]]; then
    record PASS helm "lint and template clean"
  else
    record FAIL helm "lint or template failed"
    { echo "$lint_out"; echo "$tmpl_out"; } | tail -n 40 | detail helm
  fi
elif [[ "$tmpl_count" -gt 0 ]]; then
  record SKIP helm "helm not installed"
else
  record SKIP helm "chart/templates not populated yet"
fi

# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------
printf '%s\n' "${STATUS_LINES[@]}"
[[ -s "$DETAIL" ]] && cat "$DETAIL"
echo
if [[ $FAILED -eq 0 ]]; then
  echo "=== RESULT: PASS ($TOTAL checks) ==="
  exit 0
fi
echo "=== RESULT: FAIL ($FAILED of $TOTAL checks) ==="
exit 1
