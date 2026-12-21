"""Run the candidate quickstart's configured Make targets."""

import argparse
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys

try:
    import yaml
except ImportError:
    print("[blocked] Install PyYAML for the factory gate runner.", file=sys.stderr)
    raise SystemExit(2)


CHECKS = {
    "lint": "foundation",
    "typecheck": "foundation",
    "test": "foundation",
    "generated": "interfaces",
    "test-integration": "interfaces",
    "helm-lint": "helm",
    "helm-template": "helm",
}
STAGES = ("foundation", "component", "interfaces", "helm", "final")


def run(command, *, cwd=None, capture=False):
    print("$ " + shlex.join(command), flush=True)
    try:
        result = subprocess.run(
            command, cwd=cwd, timeout=300, check=False, text=True, errors="replace",
            stdout=subprocess.PIPE if capture else None,
            stderr=subprocess.STDOUT if capture else None,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        print(error)
        return None, ""
    output = result.stdout or ""
    if output:
        print(output, end="" if output.endswith("\n") else "\n", flush=True)
    print(f"exit {result.returncode}", flush=True)
    return result.returncode, output


def check(name, config, stage, *, cwd=None, expected_failure=None):
    if STAGES.index(stage) < STAGES.index(CHECKS[name]):
        return "inapplicable", f"starts at {CHECKS[name]}"
    if isinstance(config, str) and config.strip() and name in {
        "typecheck", "generated", "test-integration"
    }:
        return "inapplicable", config
    if not isinstance(config, dict):
        return "blocked", "missing check configuration"
    target = config.get("target")
    prerequisites = config.get("prerequisites")
    if (
        not isinstance(target, str)
        or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]*", target)
        or not isinstance(prerequisites, list)
        or not all(
            isinstance(probe, list) and probe and
            all(isinstance(word, str) and word for word in probe)
            for probe in prerequisites
        )
    ):
        return "blocked", "configure a Make target and prerequisite command arrays"
    if name.startswith("helm-") and target != name:
        return "blocked", f"configure the existing {name} target"
    if not shutil.which("make"):
        return "blocked", "make is unavailable"
    for probe in prerequisites:
        code, _ = run(probe, cwd=cwd)
        if code != 0:
            return "blocked", f"prerequisite unavailable: {shlex.join(probe)}"
    code, _ = run(["make", "-q", target], cwd=cwd)
    if code not in {0, 1}:
        return "blocked", f"Make cannot resolve {target}; check target and prerequisite configuration"
    code, output = run(["make", target], cwd=cwd, capture=expected_failure is not None)
    if code is None or code < 0 or code in {126, 127}:
        return "blocked", f"could not execute make {target}"
    if expected_failure is None:
        return ("passed" if code == 0 else "failed"), f"make {target}"
    if code == 0:
        return "failed", f"make {target} accepted the broken fixture"
    if expected_failure not in output:
        return "failed", f"make {target} failed without the expected diagnostic: {expected_failure!r}"
    return "passed", f"make {target} rejected the broken fixture with the expected diagnostic"


def validate_check(name, config, stage, fixture, expected_failure):
    print(f"Valid input in {Path.cwd()}", flush=True)
    status, detail = check(name, config, stage)
    if status == "inapplicable":
        return "blocked", f"{name} is inapplicable at this stage: {detail}"
    print(f"[{status}] {name} valid input: {detail}", flush=True)
    if status != "passed":
        return status, "the valid input must pass before testing the broken fixture"
    print(f"Broken input in {fixture}", flush=True)
    return check(name, config, stage, cwd=fixture, expected_failure=expected_failure)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=STAGES, required=True)
    parser.add_argument("--config", type=Path, default=Path(".qs-factory/pipeline/implementation-gates.yaml"))
    parser.add_argument("--validate-check", choices=tuple(CHECKS))
    parser.add_argument("--negative-fixture", type=Path)
    parser.add_argument("--expected-failure", help="literal diagnostic expected from the bad input")
    args = parser.parse_args()
    validation_args = (args.validate_check, args.negative_fixture, args.expected_failure)
    if any(value is not None for value in validation_args) and not all(validation_args):
        parser.error("use --validate-check, --negative-fixture and --expected-failure together")
    if args.validate_check:
        fixture = args.negative_fixture.resolve()
        candidate = Path.cwd().resolve()
        if not fixture.is_dir() or fixture.is_relative_to(candidate) or candidate.is_relative_to(fixture):
            parser.error("the fixture must be an existing directory outside the candidate checkout with no overlap")
        if not args.expected_failure.strip():
            parser.error("provide a nonempty expected diagnostic")
    try:
        config = yaml.safe_load(args.config.read_text())
        if not isinstance(config, dict) or not isinstance(config.get("checks"), dict):
            raise ValueError("expected a checks mapping")
    except (OSError, ValueError, yaml.YAMLError) as error:
        print(f"[blocked] configuration: {error}")
        return 2

    if args.validate_check:
        name = args.validate_check
        result, detail = validate_check(
            name, config["checks"].get(name), args.stage, fixture, args.expected_failure,
        )
        print(f"[{result}] {name} validation: {detail}", flush=True)
    else:
        outcomes = []
        for name in CHECKS:
            status, detail = check(name, config["checks"].get(name), args.stage)
            print(f"[{status}] {name}: {detail}", flush=True)
            outcomes.append(status)
        result = "failed" if "failed" in outcomes else "blocked" if "blocked" in outcomes else "passed"
    print(f"=== RESULT: {result} ===")
    return {"passed": 0, "failed": 1, "blocked": 2}[result]


if __name__ == "__main__":
    raise SystemExit(main())
