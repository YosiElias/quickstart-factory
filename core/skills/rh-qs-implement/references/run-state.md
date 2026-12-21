# Implementation run state

From the factory root, use `python3 <skill>/scripts/run_state.py <run-dir> <action>` with
`<run-dir>` set to the factory’s ignored `.tmp/<slug>/implement/`. Keep one active writer per run.

- `start <canonical-checkout> [--prd <path>]` records Git and pins design inputs under `inputs/`.
  A clean checkout is the candidate. A dirty checkout gets a retained worktree and branch at
  the starting commit. Read the design copies even when the original files were ignored by Git.
- Keep the planner's working spec and the unchanged reviewed copy in the run directory. Check the
  working file against the reviewed copy's SHA-256 before running
  `approve <spec> --decision <exact approval>` on the working spec. The run state records a
  normalized plan revision covering requirements, approaches, decisions, and input references.
  The main agent can add criterion commands and results, deviations, and generated contract hashes
  without changing that plan revision.
- `begin <unit>` saves the pre-task commit against which to check scope. Give the worker a
  literal write allowlist: the foundation owns workspace configuration, lockfiles and gate
  configuration, the contract author owns `contracts/`, and the Helm integrator owns the chart
  and deployment files. A component owns its approved package paths. Route shared edits
  to their owners and gate them as separate units. Run
  `python3 <skill>/scripts/check_scope.py --baseline <pre-task-commit> --allow packages/api/`
  from the candidate, repeating `--allow` for each approved file or directory. A trailing slash
  denotes a directory. Git scope includes committed, staged, unstaged and untracked paths.
- Save attempt evidence under the run directory and use `record <result> <report>`. Record
  outstanding questions and blockers with `pending <reason>`. The main agent commits after a
  passing gate and uses `accept <report>` to advance the verified commit. Stage any intentionally
  tracked ignored paths before recording a passing result. The state binds the passing report to
  the candidate tree and checks both at acceptance. Status shows the recorded attempts and pending
  blocker so the owner can use the latest evidence to decide whether a distinct fix is available.
- After interruption, use `status` to reconcile Git, approval, pinned inputs and the active unit.
  Continue from the last accepted commit. Inspect in-flight changes against the unit’s baseline.
  If a commit was made before the accept step, reconcile the saved report against that commit
  and recheck when the candidate tree or evidence differs. Reuse accepted evidence and approval while their inputs match.
- For final verification, begin a final unit on a clean source commit and hand that commit to
  the verifier. Keep its report and draft manifest in scratch. Publish the approved spec with
  evidence, manifest and report together in an artifact-only child commit. Keep the tested source
  hash in the manifest’s `verification.tested_commit` and report. Use
  `accept <report> --tested-commit <source-commit>` for the final Git check. Stage the named
  handoff artifacts and gate configuration explicitly if the quickstart ignores factory files.
- If the canonical checkout was dirty, give the user the branch and delivery hash without moving
  their branch, index or working files. Once the canonical checkout contains the verified
  delivery and final artifacts, run the dashboard checkpoint there from the factory root.
