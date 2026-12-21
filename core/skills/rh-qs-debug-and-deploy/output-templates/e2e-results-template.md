# E2E Results Output Schema

Write `{state_dir}/e2e-results.yaml` with this structure:

```yaml
test_plan_source: TEST-PLAN.md  # or wherever test steps were found
namespace: myns
deployed_revision: "release 8"
timestamp: "2026-06-18T12:00:00Z"

summary:
  total_tests: 5
  passed: 2
  failed: 2
  skipped: 1
  blocked: 0

ui_verification:
  status: fail  # pass | fail | blocked | not_applicable
  entry_url: https://app-route-myns.apps.cluster.example.com

tests:
  - name: "PostgreSQL connectivity"
    section: "Infrastructure Verification"
    command: "oc exec deploy/app-server -n myns -- pg_isready -h postgresql-svc"
    expected: "accepting connections"
    actual: "postgresql-svc:5432 - accepting connections"
    status: pass

  - name: "Redis connectivity"
    section: "Infrastructure Verification"
    command: "oc exec deploy/app-server -n myns -- redis-cli -h redis-svc ping"
    expected: "PONG"
    actual: "PONG"
    status: pass

  - name: "API health endpoint"
    section: "Functional Verification"
    command: "curl -sk https://app-route-myns.apps.cluster.example.com/health"
    expected: "HTTP 200 with JSON status"
    actual: "503 Service Unavailable"
    status: fail
    error_detail: "App server returns 503 - upstream embedding service not responding on expected port"

  - name: "Embedding query"
    section: "Functional Verification"
    command: "curl -sk -X POST https://app-route-myns.apps.cluster.example.com/v1/embeddings -d '{\"text\": \"test\"}'"
    expected: "HTTP 200 with embedding vector"
    actual: "Skipped - API not available (depends on health endpoint)"
    status: skipped
    skip_reason: "Prerequisite test 'API health endpoint' failed"

  - name: "Submit a document and view the result"
    journey_id: submit-document
    section: "Browser Verification"
    inputs: ["First visit", "Documented sample document"]
    steps:
      - "Open the deployed UI, sign in and return to the upload page"
      - "Upload the documented sample and submit"
      - "Open the result"
    expected: "The result page shows the processed document"
    actual: "Sign-in returned to the upload page. Submitting the sample displayed 'Processing unavailable'."
    status: fail
    diagnostics:
      - "Opening a previously processed document succeeded. New submissions still fail."
    error_detail: "The browser request to the embedding API returns HTTP 503"
    evidence: ".tmp/my-quickstart/debug/browser-submit-error.png"

# Include when required tests failed, were skipped, or remain blocked.
failure_summary: |
  API health and browser submission failed with HTTP 503. Embedding query was skipped
  because the API was unavailable. Check the embedding service and its configured port.
```

## Rules

- Include every required test and journey. Keep the original test name or ID and link approved journeys by `journey_id`. Record scenario `inputs`, steps and `expected` outcome, excluding sensitive values.
- Record the deployed release or artifact identity in `deployed_revision`. On focused retests, mark carried results with their original `verified_revision`. Only evidence from the final revision counts toward success.
- Preserve observed failures until the original scenario passes. If a retry cannot run, retain the failure and add the reason. Keep alternate inputs or paths in `diagnostics`, outside the totals.
- For browser checks, record what the user could do and see. DOM or accessibility observations suffice for interactions and text. Record any unverified visual requirements separately.
- Use `-n <namespace>` on every oc command.
- For checks without an observed failure, use `skipped` when a prerequisite failed or `blocked` when access or tooling prevented execution. Give the reason and any pending browser steps and route.
- Set `ui_verification.status` to `pass` after all required browser journeys pass, `fail` if any failed, or `blocked` if required coverage is incomplete. Use `not_applicable` with the reason when the selected deployment has no UI.
- Update the summary and `failure_summary` from the current per-test results.
