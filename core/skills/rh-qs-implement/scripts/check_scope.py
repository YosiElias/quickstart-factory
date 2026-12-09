"""Check the literal Git paths changed since a work unit started."""

import argparse
import os
from pathlib import PurePosixPath
import subprocess
import sys


def git(*args):
    return subprocess.check_output(["git", *args])


def names(*args):
    return {os.fsdecode(name) for name in git(*args).split(b"\0") if name}


def changed_paths(baseline):
    subprocess.run(["git", "merge-base", "--is-ancestor", baseline, "HEAD"], check=True)
    diff = ("diff", "--name-only", "--no-renames", "-z")
    paths = names(*diff, baseline, "HEAD", "--")
    paths |= names(*diff, "--cached", "HEAD", "--")
    paths |= names(*diff, "--")
    paths |= names("ls-files", "--others", "--exclude-standard", "-z")
    return paths


def outside_scope(baseline, allow):
    for path in allow:
        normalized = path.rstrip("/")
        if normalized in {"", "."} or str(PurePosixPath(normalized)) != normalized or (
            PurePosixPath(normalized).is_absolute() or ".." in PurePosixPath(normalized).parts
        ):
            raise ValueError(f"expected a literal repo-relative path: {path!r}")
    return sorted(
        path for path in changed_paths(baseline)
        if not any(path.startswith(rule) if rule.endswith("/") else path == rule for rule in allow)
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--baseline", required=True)
    parser.add_argument("--allow", action="append", default=[], help="literal file, or directory with trailing /")
    args = parser.parse_args()
    try:
        stray = outside_scope(args.baseline, args.allow)
    except (ValueError, subprocess.CalledProcessError) as error:
        print(f"[blocked] scope: {error}")
        return 2
    if stray:
        print("[failed] scope: paths outside the work unit")
        for path in stray:
            print(repr(path))
        return 1
    print("[passed] scope")
    return 0


if __name__ == "__main__":
    sys.exit(main())
