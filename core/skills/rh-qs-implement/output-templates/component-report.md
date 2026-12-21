# Output template — component report

**Written by:** `component-implementer`, `foundation-builder`, `helm-integrator`
**Saved to:** the assigned report path in the factory run directory

Save the report and complete command logs at the assigned paths. Return the short worker result
with links to those files. The main agent reads the evidence it needs to check acceptance or
route a fix. A passing claim requires actual command output.

```json
{
  "component_id": "backend",
  "status": "complete | blocked",

  "files_written": [
    {"path": "packages/api/src/api/main.py", "lines": 84, "purpose": "FastAPI app factory"}
  ],
  "files_modified": [],

  "exports": [
    {"symbol": "create_app", "signature": "def create_app() -> FastAPI", "module": "api.main"},
    {"symbol": "StoreService", "signature": "class StoreService(Protocol)", "module": "api.services.store"}
  ],

  "contracts_satisfied": [
    {"contract_id": "api-http", "how": "All 7 paths implemented; test_openapi_contract.py compares the generated document to the frozen file"}
  ],

  "kb_applied": [
    {
      "kb_file": "components/fastapi-backend.md",
      "pinned_approach": "Lifespan-managed async engine",
      "where": "packages/api/src/api/main.py lifespan()",
      "gotchas_covered": [
        {"gotcha": "asyncpg rejects the postgresql:// scheme", "test": "packages/api/tests/test_config.py::test_dsn_scheme_normalised"}
      ]
    }
  ],

  "acceptance_evidence": [
    {
      "criterion_id": "backend-ac-1",
      "command": "uv run pytest packages/api/tests/test_openapi_contract.py -q",
      "exit_code": 0,
      "output": "1 passed in 0.42s",
      "log_path": "<assigned log path>"
    }
  ],

  "deviations": [
    {
      "expected": "files_to_create listed src/api/routes/items.py only",
      "actual": "Also created src/api/routes/__init__.py",
      "reason": "Package marker required for the import path the spec specifies",
      "spec_amendment_needed": false
    }
  ],

  "open_questions": [
    {"question": "The contract allows a null category; should the UI render it as 'Uncategorised'?", "blocking": false}
  ]
}
```

## Rules

- **`acceptance_evidence.output` is real captured output.** Not a summary, not a claim, not "tests
  pass". The main agent checks that the command string matches the criterion's `verify.command` and
  that `exit_code` is present. Paraphrased output is a failed report.
- **`kb_applied` empty when a KB digest was supplied** means the prior work was ignored. The main
  agent re-runs the component.
- **Every `gotchas` entry from the digest needs a `test`** in `gotchas_covered`, or an explicit
  deviation saying why it could not be tested.
- **`files_written` must not include anything in `files_you_may_not_touch`.** The gate catches this
  independently, but reporting it honestly is what distinguishes a mistake from a cover-up.
- **`status: blocked`** is a legitimate outcome. Report what blocked you and stop — do not improvise
  around a frozen contract or an unanswered question.
