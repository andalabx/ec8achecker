#!/usr/bin/env python3
"""Deterministic verification for a Liskov change in this repository.

Checks the commit identity, the branch, the absence of a remote, the test suite and
whitespace errors. Exits non-zero if any check fails and prints the checks as JSON.
"""

import json
import shutil
import subprocess
import sys

REPO = "/home/liskov/work/repos/naijaocr"
EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"


def run(args, cwd=REPO):
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True)


def pick_python():
    """First interpreter that can import pytest. This host's python3 cannot."""
    for candidate in (sys.executable, "python3.12", "python3"):
        resolved = shutil.which(candidate) or candidate
        probe = run([resolved, "-c", "import pytest"])
        if probe.returncode == 0:
            return resolved
    return None


def main():
    python = pick_python()
    tests = (
        run([python, "-m", "pytest", "-q"])
        if python
        else subprocess.CompletedProcess([], 1, "", "no interpreter with pytest found")
    )
    name = run(["git", "log", "-1", "--format=%an"]).stdout.strip()
    email = run(["git", "log", "-1", "--format=%ae"]).stdout.strip()
    branch = run(["git", "branch", "--show-current"]).stdout.strip()
    remotes = run(["git", "remote"]).stdout.strip()
    # First commit in a repository has no parent, so diff against the empty tree.
    base = "HEAD~1" if run(["git", "rev-parse", "--verify", "-q", "HEAD~1"]).returncode == 0 else EMPTY_TREE
    diff_check = run(["git", "diff", "--check", base, "HEAD"])

    checks = {
        "author_ok": name == "Anda Usman",
        "email_ok": email in {"anda@andausman.com", "anda@andalabx.com"},
        "branch_not_main": bool(branch) and branch != "main",
        "no_remote": not remotes,
        "tests_pass": tests.returncode == 0,
        "diff_whitespace_ok": diff_check.returncode == 0,
    }
    print(
        json.dumps(
            {
                "repo": REPO,
                "commit": run(["git", "log", "-1", "--oneline"]).stdout.strip(),
                "interpreter": python,
                "checks": checks,
                "test_output": (tests.stdout or tests.stderr)[-800:],
                "diff_check": diff_check.stdout[-400:],
            },
            indent=2,
        )
    )
    return 0 if all(checks.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
