# Runtime preflight

Run after deployment option selection, from the factory root.

```bash
python3 <skill>/scripts/runtime_preflight.py <project-path> <state-dir>/deploy-analysis.yaml --describe
```

Check the listed required inputs for the selected option. For a chart value, verify the
effective value from the selected command's defaults, overlays and overrides. For an
external resource, verify the reference in the selected namespace using read-only checks.
For credentials, check the named Secret key without printing its value. An empty or
placeholder value, missing resource or key, or inaccessible check is unresolved.

Save successful checks with their evidence references at `<state-dir>/runtime-preflight.yaml`.
Use the `plan_hash` from `--describe` and exclude credential values from all evidence.

```yaml
plan_hash: "sha256:..."
resolved:
  external-model-url: "Verified the configured endpoint in the selected Helm values overlay."
  external-model-key: "Secret model-credentials has key api-key in the selected namespace."
```

```bash
python3 <skill>/scripts/runtime_preflight.py <project-path> <state-dir>/deploy-analysis.yaml \
  --evidence <state-dir>/runtime-preflight.yaml
```

Both the main agent and the executor use this gate. A blocked result lists the reference and
operator action for each unresolved required input. Recheck after the operator resolves them.
Changing the selected option, namespace, commands or required inventory invalidates earlier
evidence. The deploy executor starts only after the gate passes.
