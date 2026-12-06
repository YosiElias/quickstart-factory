"""Persist approval and Git checkpoints for an implementation run."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

import yaml

from check_spec import SpecLoader, validate


PIPELINE = ".qs-factory/pipeline/"
DESIGNS = ".qs-factory/designs/"
INPUTS = (DESIGNS + "architecture-spec.yaml", DESIGNS + "architecture-diagram.mmd")
PRD = ".qs-factory/prds/prd.md"
MANIFEST = PIPELINE + "implementation-manifest.yaml"
REPORT = PIPELINE + "implementation-report.md"
SPEC = PIPELINE + "implementation-spec.yaml"


def git(repo, *args):
    return subprocess.check_output(["git", "-C", repo, *args])


def head(repo):
    return git(repo, "rev-parse", "HEAD").decode().strip()


def branch(repo):
    return git(repo, "rev-parse", "--abbrev-ref", "HEAD").decode().strip()


def dirty(repo):
    return bool(git(repo, "status", "--porcelain", "-z", "--untracked-files=all"))


def digest(content):
    return "sha256:" + hashlib.sha256(content).hexdigest()


def candidate_tree(repo, directory):
    # Use a private index so recording evidence leaves the real staging area intact.
    index = Path(git(repo, "rev-parse", "--path-format=absolute", "--git-path", "index").decode().strip())
    with tempfile.TemporaryDirectory(dir=directory) as scratch:
        private = Path(scratch) / "index"
        env = {**os.environ, "GIT_INDEX_FILE": str(private)}
        if index.exists():
            private.write_bytes(index.read_bytes())
        else:
            subprocess.run(["git", "-C", repo, "read-tree", "HEAD"], env=env, check=True)
        subprocess.run(["git", "-C", repo, "add", "-A"], env=env, check=True)
        return subprocess.check_output(["git", "-C", repo, "write-tree"], env=env).decode().strip()


def plan_revision(path):
    spec = yaml.load(path.read_text(), Loader=SpecLoader)
    validate(spec)
    for group in [spec["acceptance_criteria"], *(unit["acceptance_criteria"] for unit in spec["components"].values())]:
        for criterion in group:
            for key in ("status", "evidence"):
                criterion.pop(key, None)
            criterion["verify"].pop("command", None)
    for contract in spec["contracts"]:
        contract.pop("content_hash", None)
    spec.pop("deviations", None)
    return digest(json.dumps(spec, sort_keys=True, default=str).encode())


def save(path, state):
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(state, indent=2) + "\n")
    temporary.replace(path)


def start(directory, canonical, prd):
    canonical = canonical.resolve()
    if Path(git(canonical, "rev-parse", "--show-toplevel").decode().strip()) != canonical:
        raise ValueError("provide the canonical quickstart repository root")
    baseline = head(canonical)
    paths = [*INPUTS]
    if prd:
        prd = prd.resolve().relative_to(canonical).as_posix()
        paths.append(prd)
    elif (canonical / PRD).is_file():
        paths.append(PRD)
    contents = {path: (canonical / path).read_bytes() for path in paths}
    directory.mkdir(parents=True, exist_ok=True)
    for path, content in contents.items():
        pinned = directory / "inputs" / path
        pinned.parent.mkdir(parents=True, exist_ok=True)
        pinned.write_bytes(content)
    checkout = canonical
    if dirty(canonical):
        checkout = directory / "worktree"
        implementation_branch = f"qs-factory/implement-{canonical.name}-{baseline[:12]}"
        if not checkout.exists():
            git(canonical, "worktree", "add", "-b", implementation_branch, checkout, baseline)
        elif branch(checkout) != implementation_branch or head(checkout) != baseline or dirty(checkout):
            raise ValueError("existing worktree lacks matching run state; inspect it before reuse")
    return {
        "canonical": str(canonical),
        "checkout": str(checkout),
        "branch": branch(checkout),
        "starting_commit": baseline,
        "input_hashes": {path: digest(content) for path, content in contents.items()},
        "approval": None,
        "active_unit": None,
        "last_accepted_commit": baseline,
        "accepted_units": {},
        "pending": None,
        "final": None,
    }


def verify_inputs(directory, state):
    if set(state["input_hashes"]) == set(INPUTS) and (Path(state["canonical"]) / PRD).is_file():
        raise ValueError("a PRD was added after planning; reconcile design inputs before continuing")
    for relative, expected in state["input_hashes"].items():
        for root in (directory / "inputs", Path(state["canonical"])):
            if digest((root / relative).read_bytes()) != expected:
                raise ValueError(f"{root / relative} changed; reconcile design inputs before continuing")


def reconcile(directory, state):
    verify_inputs(directory, state)
    repo = state["checkout"]
    if branch(repo) != state["branch"]:
        raise ValueError("candidate branch changed; reconcile it before continuing")
    revision = head(repo)
    accepted = state["last_accepted_commit"]
    subprocess.run(["git", "-C", repo, "merge-base", "--is-ancestor", accepted, revision], check=True)
    if not state["active_unit"] and (revision != accepted or dirty(repo)):
        raise ValueError("candidate changed outside an active unit; inspect Git before continuing")
    approval = state["approval"]
    active = state["active_unit"] or {}
    failed_attempts = sum(attempt["result"] == "failed" for attempt in active.get("attempts", []))
    return {
        **state, "head": revision, "dirty": dirty(repo),
        "implementation_retries_remaining": max(0, min(2, 3 - failed_attempts)),
        "approval_matches": bool(approval and plan_revision(Path(approval["spec"])) == approval["revision"]),
        "canonical_contains_delivery": canonical_has_delivery(state),
    }


def canonical_has_delivery(state):
    if not state["final"]:
        return False
    repo = state["canonical"]
    delivered = state["final"]["delivered_commit"]
    if head(repo) != delivered:
        return False
    return not dirty(repo)


def verify_delivery(repo, report, tested, delivered):
    if git(repo, "rev-list", "--parents", "-n", "1", delivered).decode().split()[1:] != [tested]:
        raise ValueError("final artifacts must be committed directly on the tested source revision")
    paths = set(git(repo, "diff", "--name-only", "--no-renames", "-z", tested, delivered).decode().split("\0"))
    if not {MANIFEST, REPORT} <= paths or paths - {"", MANIFEST, REPORT, SPEC}:
        raise ValueError("the delivery commit must contain the final manifest and report, with only pipeline artifacts changed")
    manifest = yaml.safe_load(git(repo, "show", f"{delivered}:{MANIFEST}"))
    if manifest.get("verification", {}).get("tested_commit") != tested:
        raise ValueError("manifest tested_commit does not match the tested source")
    content = git(repo, "show", f"{delivered}:{REPORT}")
    if report.read_bytes() != content or tested.encode() not in content:
        raise ValueError("committed report must match the saved evidence and name the tested source")


def update(directory, state, args):
    info = reconcile(directory, state)
    active = state["active_unit"]
    repo = state["checkout"]
    if args.action == "approve":
        if not args.decision.strip():
            raise ValueError("record the exact approval decision")
        state["approval"] = {"spec": str(args.spec.resolve()), "revision": plan_revision(args.spec),
                             "decision": args.decision}
        state["pending"] = None
    elif args.action == "pending":
        state["pending"] = args.reason
    elif args.action == "begin":
        if not info["approval_matches"] or info["dirty"] or active or state["final"]:
            raise ValueError("begin requires a matching approval and a clean, idle candidate")
        state["active_unit"] = {"id": args.unit, "baseline": info["head"]}
        state["pending"] = None
    elif args.action == "record":
        if not active or not args.report.resolve().is_relative_to(directory) or not args.report.is_file():
            raise ValueError("record the attempt report under the run directory for the active unit")
        attempts = active.setdefault("attempts", [])
        report = str(args.report.resolve())
        if any(attempt["report"] == report for attempt in attempts):
            raise ValueError("use a distinct report path for each attempt")
        attempt = {"result": args.result, "report": report, "report_hash": digest(args.report.read_bytes())}
        if args.result == "passed":
            attempt["tree"] = candidate_tree(repo, directory)
        attempts.append(attempt)
    elif args.action == "accept":
        if not active or info["dirty"] or not info["approval_matches"]:
            raise ValueError("accept requires an active unit, matching approval and clean candidate")
        report = str(args.report.resolve())
        latest = active.get("attempts", [{}])[-1]
        if latest.get("result") != "passed" or latest.get("report") != report:
            raise ValueError("accept requires the latest recorded passing report")
        if digest(args.report.read_bytes()) != latest["report_hash"]:
            raise ValueError("the passing report changed after recording")
        revision = info["head"]
        evidence_revision = args.tested_commit or revision
        if git(repo, "rev-parse", f"{evidence_revision}^{{tree}}").decode().strip() != latest["tree"]:
            raise ValueError("the commit tree differs from the passing candidate")
        if args.tested_commit:
            if args.tested_commit != active["baseline"]:
                raise ValueError("final verification must test the active unit's baseline")
            verify_delivery(repo, args.report, args.tested_commit, revision)
            state["final"] = {"tested_commit": args.tested_commit, "delivered_commit": revision}
        state["last_accepted_commit"] = revision
        state["accepted_units"][active["id"]] = {**active, "commit": revision}
        state["active_unit"] = None
        state["pending"] = None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    actions = parser.add_subparsers(dest="action", required=True)
    init = actions.add_parser("start")
    init.add_argument("canonical", type=Path)
    init.add_argument("--prd", type=Path)
    actions.add_parser("status")
    approve = actions.add_parser("approve")
    approve.add_argument("spec", type=Path)
    approve.add_argument("--decision", required=True)
    actions.add_parser("begin").add_argument("unit")
    actions.add_parser("pending").add_argument("reason")
    record = actions.add_parser("record")
    record.add_argument("result", choices=("passed", "failed", "blocked", "inapplicable"))
    record.add_argument("report", type=Path)
    accept = actions.add_parser("accept")
    accept.add_argument("report", type=Path)
    accept.add_argument("--tested-commit")
    args = parser.parse_args()
    directory = args.directory.resolve()
    path = directory / "state.json"
    try:
        if args.action == "start" and not path.exists():
            state = start(directory, args.canonical, args.prd)
            save(path, state)
        else:
            state = json.loads(path.read_text())
            if args.action == "start" and str(args.canonical.resolve()) != state["canonical"]:
                raise ValueError("existing run belongs to a different canonical checkout")
        if args.action not in {"start", "status"}:
            update(directory, state, args)
            save(path, state)
        print(json.dumps(reconcile(directory, state), indent=2))
    except (OSError, ValueError, TypeError, AttributeError, yaml.YAMLError, subprocess.CalledProcessError) as error:
        parser.exit(2, f"Implementation run blocked: {error}\n")


if __name__ == "__main__":
    main()
