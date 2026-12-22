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
    def test_project_targets_and_retry_results(self):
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
