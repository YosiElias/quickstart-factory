from pathlib import Path
import json
import re
import subprocess
import tempfile
import unittest

import yaml

SKILL = Path(__file__).resolve().parents[3] / "core/skills/rh-qs-implement"


class RunStateTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.canonical = self.root / "project"
        self.canonical.mkdir()
        self.run_dir = self.root / ".tmp/project/implement"
        self.git(self.canonical, "init", "-q")
        self.git(self.canonical, "config", "user.name", "Fixture")
        self.git(self.canonical, "config", "user.email", "fixture@example.com")
        designs = self.canonical / ".qs-factory/designs"
        designs.mkdir(parents=True)
        (designs / "architecture-spec.yaml").write_text("components: [api]\n")
        (designs / "architecture-diagram.mmd").write_text("flowchart LR\n")
        (self.canonical / "README.md").write_text("baseline\n")
        self.git(self.canonical, "add", ".")
        self.git(self.canonical, "commit", "-qm", "baseline")

    def git(self, repo, *args):
        return subprocess.check_output(["git", "-C", repo, *args], text=True).strip()

    def state(self, *args, expected=0):
        result = subprocess.run(
            ["python3", SKILL / "scripts/run_state.py", self.run_dir, *args],
            text=True, capture_output=True,
        )
        self.assertEqual(result.returncode, expected, result.stderr)
        return json.loads(result.stdout) if expected == 0 else result.stderr

    def test_resume_dirty_checkout_verify_and_deliver(self):
        readme = self.canonical / "README.md"
        readme.write_text("staged edit\n")
        self.git(self.canonical, "add", "README.md")
        readme.write_text("unstaged edit\n")
        (self.canonical / "local.txt").write_text("untracked")
        design = self.canonical / ".qs-factory/designs/architecture-spec.yaml"
        design.write_text("components: [api]\n# approved local design\n")
        initial_status = self.git(self.canonical, "status", "--porcelain")
        state = self.state("start", self.canonical)
        repo = Path(state["checkout"])
        self.assertNotEqual(repo, self.canonical)
        self.assertEqual(self.git(repo, "rev-parse", "HEAD"), state["starting_commit"])
        self.assertEqual((self.run_dir / "inputs" / design.relative_to(self.canonical)).read_bytes(), design.read_bytes())

        example = (SKILL / "output-templates/implementation-spec.md").read_text()
        spec = self.run_dir / "spec.yaml"
        data = yaml.safe_load(re.search(r"```yaml\n(.*?)\n```", example, re.S)[1])
        data["components"] = {"backend": data["components"]["backend"]}
        unit = data["components"]["backend"]
        unit["depends_on"] = []
        journey = data["journeys"][0]
        journey["steps"] = [journey["steps"][1]]
        journey["criteria"] = ["backend-ac-3"]
        journey["outcome"] = "The API returns only the matching item."
        data["build_order"] = {"units": ["backend"], "cycle_breaks": []}
        for contract in data["contracts"]:
            contract["consumers"] = []
        spec.write_text(yaml.safe_dump(data))
        self.state("approve", spec, "--decision", "Approved")
        self.assertTrue(self.state("start", self.canonical)["approval_matches"])
        journey["inputs"].append("Known item ID")
        spec.write_text(yaml.safe_dump(data))
        self.assertFalse(self.state("status")["approval_matches"])
        journey["inputs"].pop()
        unit["acceptance_criteria"][0]["verify"]["command"] = "make test"
        unit["acceptance_criteria"][0]["status"] = "passed"
        data["contracts"][0]["content_hash"] = "sha256:actual"
        spec.write_text(yaml.safe_dump(data))
        self.assertTrue(self.state("status")["approval_matches"])
        unit["acceptance_criteria"][0]["statement"] += " It must also log a receipt."
        spec.write_text(yaml.safe_dump(data))
        self.assertFalse(self.state("status")["approval_matches"])
        unit["acceptance_criteria"][0]["statement"] = unit["acceptance_criteria"][0]["statement"].removesuffix(
            " It must also log a receipt."
        )
        spec.write_text(yaml.safe_dump(data))

        self.state("begin", "backend")
        (repo / "api.py").write_text("pass\n")
        outcomes = ["failed", "blocked", "failed", "failed", "failed", "passed"]
        for number, outcome in enumerate(outcomes):
            report = self.run_dir / f"backend-{number}.log"
            report.write_text(outcome)
            self.state("record", outcome, report)
        self.assertEqual(self.git(repo, "diff", "--cached", "--name-only"), "")
        self.git(repo, "add", "api.py")
        self.git(repo, "commit", "-qm", "API component")
        recovered = self.state("status")
        self.assertNotIn("implementation_retries_remaining", recovered)
        self.assertEqual([attempt["result"] for attempt in recovered["active_unit"]["attempts"]], outcomes)
        self.assertEqual(recovered["active_unit"]["attempts"][-1]["report"], str(report))
        accepted = self.state("accept", report)
        self.assertEqual(self.state("status")["last_accepted_commit"], accepted["head"])

        tested = accepted["head"]
        self.state("begin", "final")
        report = self.run_dir / "final.md"
        report.write_text(f"Passed at {tested}\n")
        self.state("record", "passed", report)
        pipeline = repo / ".qs-factory/pipeline"
        pipeline.mkdir()
        (pipeline / "implementation-report.md").write_bytes(report.read_bytes())
        manifest = pipeline / "implementation-manifest.yaml"
        manifest.write_text("verification: {tested_commit: wrong}\n")
        self.git(repo, "add", ".")
        self.git(repo, "commit", "-qm", "Evidence")
        self.assertIn("tested_commit does not match", self.state("accept", report, "--tested-commit", tested, expected=2))
        manifest.write_text(f"verification: {{tested_commit: {tested}}}\n")
        self.git(repo, "add", ".")
        self.git(repo, "commit", "--amend", "--no-edit", "-q")
        self.assertEqual(
            self.state("accept", report, "--tested-commit", tested)["final"],
            {"tested_commit": tested, "delivered_commit": self.git(repo, "rev-parse", "HEAD")},
        )
        self.assertFalse(self.state("status")["canonical_contains_delivery"])
        self.assertEqual(self.git(self.canonical, "status", "--porcelain"), initial_status)
        self.assertEqual(self.git(self.canonical, "show", ":README.md"), "staged edit")
        self.assertEqual(readme.read_text(), "unstaged edit\n")

    def test_scope_sees_committed_staged_unstaged_and_untracked_paths(self):
        repo = self.canonical
        baseline = self.git(repo, "rev-parse", "HEAD")
        (repo / "packages").mkdir()
        (repo / "packages/api-extra").mkdir()
        (repo / "packages/api-extra/change.py").touch()
        self.git(repo, "add", ".")
        self.git(repo, "commit", "-qm", "stray committed change")
        (repo / "staged").touch()
        self.git(repo, "add", "staged")
        (repo / "README.md").write_text("unstaged")
        (repo / "untracked\npath").touch()
        (repo / "packages/api[1]").mkdir()
        (repo / "packages/api[1]/ok.py").touch()
        result = subprocess.run(
            ["python3", SKILL / "scripts/check_scope.py", "--baseline", baseline,
             "--allow", "packages/api[1]/"], cwd=repo, text=True, capture_output=True,
        )
        self.assertEqual(result.returncode, 1, result.stderr)
        for path in ("packages/api-extra/change.py", "staged", "README.md", "untracked\\npath"):
            self.assertIn(path, result.stdout)
        self.assertNotIn("ok.py", result.stdout)

    def test_start_clean_reuses_canonical_checkout(self):
        state = self.state("start", self.canonical)
        self.assertEqual(state["checkout"], str(self.canonical))


if __name__ == "__main__":
    unittest.main()
