import importlib.util
from pathlib import Path
import re
import subprocess
import tempfile
import unittest

import yaml

SKILL = Path(__file__).resolve().parents[3] / "core/skills/rh-qs-implement"
spec = importlib.util.spec_from_file_location("check_spec", SKILL / "scripts/check_spec.py")
check_spec = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_spec)


class GateTests(unittest.TestCase):
    def test_project_targets_and_gate_results(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "Makefile").write_text(
                ".PHONY: lint typecheck test\n"
                "lint:\n\t@true\n"
                "typecheck:\n\t@./mypy --config-file config/mypy.ini packages/\n"
                "test:\n\t@python3 -B -m unittest test_api\n"
            )
            mypy = root / "mypy"
            mypy.write_text('#!/bin/sh\n[ "$*" = "--config-file config/mypy.ini packages/" ]\n')
            mypy.chmod(0o755)
            api_test = root / "test_api.py"
            api_test.write_text(
                "import unittest\n"
                "class ApiTest(unittest.TestCase):\n"
                "    def test_response(self): self.assertEqual(200, 200)\n"
            )
            config = {"checks": {
                name: {"target": name, "prerequisites": []}
                for name in ("lint", "typecheck", "test")
            }}

            def gate(expected):
                (root / "gates.yaml").write_text(yaml.safe_dump(config))
                result = subprocess.run(
                    ["bash", SKILL / "scripts/component-gate.sh", "--stage", "component",
                     "--config", "gates.yaml"], cwd=root, text=True, capture_output=True,
                )
                self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
                return result.stdout

            self.assertIn("[passed] typecheck: make typecheck", gate(0))
            config["checks"]["typecheck"]["prerequisites"] = [["./missing-mypy"]]
            self.assertIn("[blocked] typecheck", gate(2))
            config["checks"]["typecheck"]["prerequisites"] = []
            config["checks"]["typecheck"]["target"] = "missing-target"
            self.assertIn("[blocked] typecheck", gate(2))
            config["checks"]["typecheck"]["target"] = "typecheck"
            api_test.write_text(api_test.read_text().replace("200, 200", "500, 200"))
            self.assertIn("[failed] test: make test", gate(1))

    def test_check_validation_rejects_false_green_and_wrong_failure(self):
        with tempfile.TemporaryDirectory() as directory:
            candidate = Path(directory) / "candidate"
            fixture = Path(directory) / "fixture"
            makefile = (
                ".PHONY: check-generated\n"
                "check-generated:\n"
                "\t@if ! cmp -s contract.txt types.txt; then "
                "echo 'generated types have drifted' >&2; exit 1; fi\n"
            )
            for root, types in ((candidate, "expected\n"), (fixture, "stale\n")):
                root.mkdir()
                (root / "Makefile").write_text(makefile)
                (root / "contract.txt").write_text("expected\n")
                (root / "types.txt").write_text(types)
            (candidate / "gates.yaml").write_text(yaml.safe_dump({"checks": {
                "generated": {"target": "check-generated", "prerequisites": []},
            }}))

            def validate(expected_code, diagnostic="generated types have drifted", stage="interfaces", fixture_path=fixture):
                result = subprocess.run(
                    ["bash", SKILL / "scripts/component-gate.sh", "--stage", stage,
                     "--config", "gates.yaml", "--validate-check", "generated",
                     "--negative-fixture", fixture_path, "--expected-failure", diagnostic],
                    cwd=candidate, text=True, capture_output=True,
                )
                self.assertEqual(result.returncode, expected_code, result.stdout + result.stderr)
                return result.stdout + result.stderr

            output = validate(0)
            self.assertIn("[passed] generated valid input: make check-generated", output)
            self.assertIn("generated types have drifted", output)
            self.assertIn("rejected the broken fixture with the expected diagnostic", output)
            self.assertIn("failed without the expected diagnostic", validate(1, "unrelated diagnostic"))
            self.assertIn("inapplicable at this stage", validate(2, stage="foundation"))

            nested = candidate / "fixture"
            nested.mkdir()
            for overlapping_path in (nested, candidate, candidate.parent):
                output = validate(2, fixture_path=overlapping_path)
                self.assertIn("outside the candidate checkout with no overlap", output)
                self.assertNotIn("$ make", output)

            for root in (candidate, fixture):
                (root / "Makefile").write_text(makefile.replace("exit 1", "exit 0"))
            self.assertIn("accepted the broken fixture", validate(1))

            for root in (candidate, fixture):
                (root / "Makefile").write_text(makefile)
            (candidate / "types.txt").write_text("stale\n")
            output = validate(1)
            self.assertIn("the valid input must pass", output)
            self.assertNotIn("Broken input in", output)

    def test_journey_coverage(self):
        example = (SKILL / "output-templates/implementation-spec.md").read_text()
        data = yaml.safe_load(re.search(r"```yaml\n(.*?)\n```", example, re.S)[1])
        journey = data.pop("journeys")[0]
        check_spec.validate(data, existing_approval=True)
        with self.assertRaisesRegex(ValueError, "missing journeys"):
            check_spec.validate(data)
        for journeys, error in [
            ([], "at least one workflow"),
            ([journey, journey], "duplicate ID"),
            ([dict(journey, inputs="text")], "inputs must be a list"),
            ([dict(journey, steps=[])], "missing steps"),
            ([dict(journey, outcome=" ")], "missing outcome"),
            ([dict(journey, criteria=[])], "missing criteria"),
            ([dict(journey, criteria=["unknown"])], "unknown criteria"),
        ]:
            with self.subTest(error=error), self.assertRaisesRegex(ValueError, error):
                check_spec.validate(dict(data, journeys=journeys))
        check_spec.validate(dict(data, journeys=[dict(journey, inputs=[])]))

    def test_spec_mechanical_checks(self):
        example = (SKILL / "output-templates/implementation-spec.md").read_text()
        data = yaml.safe_load(re.search(r"```yaml\n(.*?)\n```", example, re.S)[1])
        check_spec.validate(data)
        data["contracts"][0]["owner"] = "frontend"
        with self.assertRaisesRegex(ValueError, "inconsistent owner"):
            check_spec.validate(data)
        data["contracts"][0]["owner"] = "backend"
        data["acceptance_criteria"][1]["id"] = data["acceptance_criteria"][0]["id"]
        with self.assertRaisesRegex(ValueError, "duplicate ID"):
            check_spec.validate(data)
        with self.assertRaisesRegex(ValueError, "duplicate YAML key"):
            yaml.load("components: {}\ncomponents: {}\n", Loader=check_spec.SpecLoader)


if __name__ == "__main__":
    unittest.main()
