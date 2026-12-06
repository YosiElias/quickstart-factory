from pathlib import Path
import subprocess
import tempfile
import unittest

import yaml

SCRIPT = (Path(__file__).resolve().parents[3]
          / "core/skills/rh-qs-debug-and-deploy/scripts/runtime_preflight.py")


class RuntimePreflightTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.project = Path(temp.name)
        self.manifest = self.project / ".qs-factory/pipeline/implementation-manifest.yaml"
        self.manifest.parent.mkdir(parents=True)
        self.inventory = [
            {"id": "model-url", "required": True, "applies_to": ["external"],
             "value_path": "models.external.url", "action": "Set the model URL in external.yaml."},
            {"id": "model-key", "required": True, "applies_to": ["external"],
             "resource_ref": {"kind": "Secret", "name": "model-auth", "key": "api-key"},
             "action": "Create model-auth with the api-key key."},
            {"id": "optional", "required": False, "value_path": "diagnostics.url",
             "action": "Set the optional diagnostics URL."},
        ]
        self.analysis_path = self.project / "analysis.yaml"
        self.evidence_path = self.project / "evidence.yaml"
        self.options = [
            {"id": option, "deploy_commands": [{"command": f"make deploy-{option}"}]}
            for option in ("external", "in-cluster")
        ]
        self.analysis = {"namespace": "demo", "deployment_options": self.options}
        self.manifest.write_text(yaml.safe_dump({"helm": {"runtime_inputs": self.inventory}}))

    def select(self, index):
        option = self.options[index]
        self.analysis.update(selected_option_id=option["id"], deploy_commands=option["deploy_commands"])

    def run_preflight(self, *args):
        self.analysis_path.write_text(yaml.safe_dump(self.analysis))
        return subprocess.run(
            ["python3", SCRIPT, self.project, self.analysis_path, *args],
            capture_output=True, text=True,
        )

    def test_preflight_blocks_executor_until_selected_requirements_are_resolved(self):
        self.select(0)
        installs = []

        def attempt_install():
            result = self.run_preflight("--evidence", self.evidence_path)
            if result.returncode == 0:
                installs.append(self.analysis["selected_option_id"])
            return result

        result = attempt_install()
        self.assertEqual(result.returncode, 2)
        self.assertIn("Set the model URL", result.stdout)
        self.assertIn("Secret/model-auth key api-key", result.stdout)
        self.assertNotIn("optional", result.stdout)
        plan = self.run_preflight("--describe")
        self.assertEqual(plan.returncode, 0, plan.stderr)
        binding = yaml.safe_load(plan.stdout)
        evidence = {"plan_hash": binding["plan_hash"], "resolved": {"model-url": "checked overlay"}}
        self.evidence_path.write_text(yaml.safe_dump(evidence))
        self.assertEqual(attempt_install().returncode, 2)
        self.assertEqual(installs, [])
        evidence["resolved"]["model-key"] = "checked Secret key presence"
        self.evidence_path.write_text(yaml.safe_dump(evidence))
        self.assertEqual(attempt_install().returncode, 0)
        self.select(1)
        self.assertEqual(attempt_install().returncode, 0)
        self.assertEqual(installs, ["external", "in-cluster"])
        self.select(0)
        self.analysis["namespace"] = "different-namespace"
        self.assertEqual(attempt_install().returncode, 2)

    def test_older_manifest_uses_analyzer_inventory(self):
        self.manifest.write_text("helm: {chart_path: chart/}\n")
        self.select(0)
        self.assertEqual(self.run_preflight().returncode, 2)
        self.analysis["runtime_inputs"] = self.inventory
        self.assertIn("Create model-auth", self.run_preflight().stdout)
        self.select(1)
        self.assertEqual(self.run_preflight().returncode, 0)

    def test_selection_and_commands_must_match(self):
        self.select(0)
        self.analysis["deploy_commands"] = self.options[1]["deploy_commands"]
        result = self.run_preflight()
        self.assertEqual(result.returncode, 2)
        self.assertIn("deploy commands do not match", result.stderr)


if __name__ == "__main__":
    unittest.main()
