"""Classify full Git diffs and fail closed when a required CI job does not succeed."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

SCOPE_KEYS = ("backend", "frontend", "rag", "deploy_backend", "deploy_frontend")


def classify(paths: list[str]) -> dict[str, bool]:
    scope = dict.fromkeys(SCOPE_KEYS, False)
    for path in paths:
        if path.startswith((".github/",)) or path in {
            "pyproject.toml", "Dockerfile", ".dockerignore",
        }:
            scope.update(dict.fromkeys(SCOPE_KEYS, True))
        elif path.startswith(("app/", "migrations/", "scripts/", "data/")) or path in {
            "alembic.ini", ".env.example",
        }:
            # Application modules share configuration, models, and dependency wiring.
            scope.update(backend=True, rag=True, deploy_backend=True)
        elif path.startswith("tests/"):
            scope["backend"] = True
            # Test-only changes validate all DB tests, but never trigger deployment.
            scope["rag"] = True
        elif path.startswith("docs/") or path.endswith(".md") or path == "LICENSE":
            continue
        elif path.startswith("frontend/"):
            scope.update(frontend=True, deploy_frontend=True)
        else:
            # Unknown config paths cannot silently bypass CI. No deployment inferred.
            scope.update(backend=True, frontend=True, rag=True)
    scope["docs_only"] = bool(paths) and not any(scope.values())
    return scope


def classify_workflow_dispatch(event: dict[str, object]) -> dict[str, bool]:
    inputs = event.get("inputs", {})
    if not isinstance(inputs, dict):
        raise SystemExit("Missing or invalid workflow_dispatch inputs")

    deploy_backend = inputs.get("deploy_backend") in (True, "true")
    deploy_frontend = inputs.get("deploy_frontend") in (True, "true")
    return {
        "backend": deploy_backend,
        "frontend": deploy_frontend,
        "rag": deploy_backend,
        "deploy_backend": deploy_backend,
        "deploy_frontend": deploy_frontend,
        "docs_only": False,
    }


def git(*args: str) -> str:
    return subprocess.check_output(["git", *args], text=True)


def changed_paths(event: dict[str, object]) -> list[str]:
    if os.environ["GITHUB_EVENT_NAME"] == "pull_request":
        pull = event["pull_request"]
        assert isinstance(pull, dict)
        base = pull["base"]["sha"]
        head = pull["head"]["sha"]
        base = git("merge-base", base, head).strip()
    else:
        base = str(event["before"])
        head = str(event["after"])
        if base == "0" * 40:
            return [p for p in git("ls-tree", "-r", "--name-only", "-z", head).split("\0") if p]
    # Full history, NUL separation, and no rename detection cover large diffs,
    # filenames with spaces, multi-commit pushes, deletions, and both rename sides.
    output = git("diff", "--name-only", "--no-renames", "-z", base, head, "--")
    return [path for path in output.split("\0") if path]


def classify_event(event: dict[str, object]) -> dict[str, bool]:
    if os.environ["GITHUB_EVENT_NAME"] == "workflow_dispatch":
        return classify_workflow_dispatch(event)
    return classify(changed_paths(event))


def quality_gate(needs: dict[str, dict[str, object]]) -> None:
    changes = needs["changes"]
    if changes["result"] != "success":
        raise SystemExit("Change detection did not succeed")
    scope = changes["outputs"]
    assert isinstance(scope, dict)
    for job in ("backend", "frontend", "rag"):
        required = scope.get(job)
        if required not in ("true", "false"):
            raise SystemExit(f"Missing or invalid scope for {job}")
        expected = "success" if required == "true" else "skipped"
        if needs[job]["result"] != expected:
            raise SystemExit(f"{job}: expected {expected}, got {needs[job]['result']}")
    print("Every required CI workflow succeeded")


if __name__ == "__main__":
    if sys.argv[1:] == ["--quality-gate"]:
        quality_gate(json.loads(os.environ["CI_NEEDS"]))
    else:
        event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
        scope = classify_event(event)
        with Path(os.environ["GITHUB_OUTPUT"]).open("a") as output:
            for key, value in scope.items():
                output.write(f"{key}={str(value).lower()}\n")
        print(json.dumps(scope, sort_keys=True))
