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


def run(command):
    print("$ " + shlex.join(command), flush=True)
    try:
        result = subprocess.run(command, timeout=300, check=False)
    except (OSError, subprocess.TimeoutExpired) as error:
        print(error)
        return None
    print(f"exit {result.returncode}", flush=True)
    return result.returncode


def check(name, config, stage):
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
        if run(probe) != 0:
            return "blocked", f"prerequisite unavailable: {shlex.join(probe)}"
    if run(["make", "-q", target]) not in {0, 1}:
        return "blocked", f"Make cannot resolve {target}; check target and prerequisite configuration"
    result = run(["make", target])
    if result in {None, 126, 127}:
        return "blocked", f"could not execute make {target}"
    return ("passed" if result == 0 else "failed"), f"make {target}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage", choices=STAGES, required=True)
    parser.add_argument("--config", type=Path, default=Path(".qs-factory/pipeline/implementation-gates.yaml"))
    args = parser.parse_args()
    try:
        config = yaml.safe_load(args.config.read_text())
        if not isinstance(config, dict) or not isinstance(config.get("checks"), dict):
            raise ValueError("expected a checks mapping")
    except (OSError, ValueError, yaml.YAMLError) as error:
        print(f"[blocked] configuration: {error}")
        return 2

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
