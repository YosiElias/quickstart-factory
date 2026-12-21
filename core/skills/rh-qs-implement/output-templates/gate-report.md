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

Run with the candidate root as the working directory and use the absolute path to the factory's
skill directory.

```bash
bash <skill>/scripts/component-gate.sh --stage <foundation|component|interfaces|helm|final>
```

Foundation, component and final gates use the same configured targets. Generated-file and
integration checks apply once interfaces are assembled, and Helm checks apply once the chart is
populated.

## Validate a new or materially changed critical check

Use paired validation for new or materially changed checks that protect behavior required for
acceptance. Have the owner use its assigned scratch path for a disposable copy outside the candidate
checkout. Keep the same check implementation and prerequisites in the copy. Change one input to
reproduce the behavior the check is meant to reject. The gate runner uses the configured target name
in both directories. It requires the valid input to pass and the broken input to fail with the
expected diagnostic.

```bash
bash <skill>/scripts/component-gate.sh --stage interfaces --validate-check generated \
  --negative-fixture <scratch-copy> --expected-failure '<stable drift diagnostic>'
```

Use the stage where the check applies. The accepting agent checks the fixture diff, the equivalent
check implementation, and the specific diagnostic in the logs. Record the check name, candidate
revision, fixture diff, expected diagnostic, and both commands, outputs, and exit statuses in the
attempt report or linked logs. Repeat validation if the check logic or the behavior it is meant to
catch changes. For a critical check outside the configured Make targets, capture the same pair of
runs for its exact command.

## Gate results

| Result | Exit | Action |
|---|---|---|
| passed | 0 | Accept the gate when every applicable check passed and any required validation has passing evidence |
| failed | 1 | Route the failed command and evidence to its owner while the evidence supports a distinct fix |
| blocked | 2 | Resolve missing tools or configuration and rerun the affected checks |
| inapplicable | Per check | Keep the reason in the report |

If a run has both failures and blockers, preserve both outcomes and address the blocker before
rerunning the affected check. Pause when the same failure recurs without a new lead or a decision
is needed. Keep command output and exit status for every attempt.
