# Project gate configuration and results

The foundation writes `.qs-factory/pipeline/implementation-gates.yaml` from the approved plan.
Use the project's phony Make targets and non-mutating prerequisite probes. For example:

```yaml
checks:
  lint: {target: lint, prerequisites: [[ruff, --version]]}
  typecheck: {target: typecheck, prerequisites: [[mypy, --version]]}
  test: {target: test, prerequisites: [[pytest, --version]]}
  generated: No generated interfaces in this design
  test-integration: No local harness for the required flow
  helm-lint: {target: helm-lint, prerequisites: [[helm, version, --short]]}
  helm-template: {target: helm-template, prerequisites: [[helm, version, --short]]}
```

A reason string marks a design-inapplicable type, generated-file, or integration check.
For generated files, the Make target generates into scratch space, compares with candidate
files, and removes the scratch output. It must not rewrite the candidate. Use the conditional
`test-integration` target for one critical first-party flow when a local harness is feasible.

Run from the candidate root:

```bash
bash <skill>/scripts/component-gate.sh --stage <foundation|component|interfaces|helm|final>
```

Foundation, component and final gates use the same configured targets. Generated-file and
integration checks apply once interfaces are assembled, and Helm checks apply once the chart is
populated. Keep the command, output, exit status, and gate report.

| Result | Exit | Action |
|---|---|---|
| passed | 0 | Accept the gate when every applicable check passed |
| failed | 1 | Route the failed command and evidence to its owner, with up to two implementation retries |
| blocked | 2 | Resolve missing tools or configuration and rerun without spending a retry |
| inapplicable | Per check | Keep the reason in the report |

If a run has both failures and blockers, preserve both outcomes and address the blocker before
rerunning the affected check. A blocker itself spends zero retries.
