"""Guard path-based CI selection and prevent required checks being skipped."""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest


@pytest.fixture()
def scope_module() -> ModuleType:
    source = Path(__file__).resolve().parents[2] / ".github/scripts/ci_scope.py"
    spec = importlib.util.spec_from_file_location("ci_scope", source)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    ("paths", "selected", "deploy"),
    [
        (["README.md", "docs/architecture.md", "LICENSE"], set(), set()),
        (["frontend/src/App.tsx"], {"frontend"}, {"frontend"}),
        (["frontend/README.md"], set(), set()),
        (["app/core/config.py"], {"backend", "rag"}, {"backend"}),
        (["migrations/versions/new.py"], {"backend", "rag"}, {"backend"}),
        (["tests/unit/test_authentication.py"], {"backend", "rag"}, set()),
        (["data/synthetic/policy.md"], {"backend", "rag"}, {"backend"}),
        (["scripts/hr_rag_evaluation.py"], {"backend", "rag"}, {"backend"}),
        (["pyproject.toml"], {"backend", "frontend", "rag"}, {"backend", "frontend"}),
        (["Dockerfile"], {"backend", "frontend", "rag"}, {"backend", "frontend"}),
        ([".github/workflows/_rag-ci.yml"],
         {"backend", "frontend", "rag"}, {"backend", "frontend"}),
        (["unknown.conf"], {"backend", "frontend", "rag"}, set()),
        (["frontend/src/old.ts", "app/new.py"],
         {"backend", "frontend", "rag"}, {"backend", "frontend"}),
        ([], set(), set()),
    ],
)
def test_classification(
    scope_module: ModuleType, paths: list[str], selected: set[str], deploy: set[str],
) -> None:
    result = scope_module.classify(paths)
    assert {key for key in ("backend", "frontend", "rag") if result[key]} == selected
    assert {key for key in ("backend", "frontend") if result[f"deploy_{key}"]} == deploy
    assert result["docs_only"] == (bool(paths) and not selected)


def test_push_uses_entire_before_after_range(
    scope_module: ModuleType, monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = []

    def git(*args: str) -> str:
        calls.append(args)
        return "frontend/src/deleted.ts\0app/new name.py\0"

    monkeypatch.setattr(scope_module, "git", git)
    monkeypatch.setenv("GITHUB_EVENT_NAME", "push")
    assert scope_module.changed_paths({"before": "base", "after": "head"}) == [
        "frontend/src/deleted.ts", "app/new name.py",
    ]
    assert calls == [("diff", "--name-only", "--no-renames", "-z", "base", "head", "--")]


def test_pr_uses_merge_base_and_head(
    scope_module: ModuleType, monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = []

    def git(*args: str) -> str:
        calls.append(args)
        return "ancestor" if args[0] == "merge-base" else "README.md\0"

    monkeypatch.setattr(scope_module, "git", git)
    monkeypatch.setenv("GITHUB_EVENT_NAME", "pull_request")
    assert scope_module.changed_paths({
        "pull_request": {"base": {"sha": "base"}, "head": {"sha": "head"}},
    }) == ["README.md"]
    assert calls[0] == ("merge-base", "base", "head")
    assert calls[1][-3:] == ("ancestor", "head", "--")


def test_initial_push_checks_all_files(
    scope_module: ModuleType, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GITHUB_EVENT_NAME", "push")
    monkeypatch.setattr(scope_module, "git", lambda *args: "app/main.py\0README.md\0")
    assert scope_module.changed_paths({"before": "0" * 40, "after": "head"}) == [
        "app/main.py", "README.md",
    ]


@pytest.mark.parametrize(
    ("inputs", "selected", "deploy"),
    [
        ({}, set(), set()),
        (
            {"deploy_backend": "true", "deploy_frontend": "false"},
            {"backend", "rag"},
            {"backend"},
        ),
        (
            {"deploy_backend": "false", "deploy_frontend": "true"},
            {"frontend"},
            {"frontend"},
        ),
        (
            {"deploy_backend": True, "deploy_frontend": True},
            {"backend", "frontend", "rag"},
            {"backend", "frontend"},
        ),
    ],
)
def test_workflow_dispatch_uses_only_explicit_deploy_inputs(
    scope_module: ModuleType,
    monkeypatch: pytest.MonkeyPatch,
    inputs: dict[str, object],
    selected: set[str],
    deploy: set[str],
) -> None:
    monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")
    monkeypatch.setattr(
        scope_module,
        "git",
        lambda *args: pytest.fail("workflow_dispatch must not inspect a Git diff"),
    )

    result = scope_module.classify_event({"inputs": inputs})

    assert {key for key in ("backend", "frontend", "rag") if result[key]} == selected
    assert {key for key in ("backend", "frontend") if result[f"deploy_{key}"]} == deploy
    assert result["docs_only"] is False


def test_workflow_dispatch_rejects_invalid_inputs(
    scope_module: ModuleType, monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("GITHUB_EVENT_NAME", "workflow_dispatch")

    with pytest.raises(SystemExit, match="Missing or invalid workflow_dispatch inputs"):
        scope_module.classify_event({"inputs": "invalid"})


@pytest.mark.parametrize("required", [True, False])
@pytest.mark.parametrize("result", ["success", "failure", "cancelled", "skipped"])
def test_gate_rejects_unexpected_results(
    scope_module: ModuleType, required: bool, result: str,
) -> None:
    needs = {
        "changes": {"result": "success", "outputs": {
            "backend": str(required).lower(), "frontend": "false", "rag": "false",
        }},
        "backend": {"result": result},
        "frontend": {"result": "skipped"},
        "rag": {"result": "skipped"},
    }
    if result == ("success" if required else "skipped"):
        scope_module.quality_gate(needs)
    else:
        with pytest.raises(SystemExit):
            scope_module.quality_gate(needs)


@pytest.mark.parametrize("result", ["failure", "cancelled", "skipped"])
def test_detection_failure_blocks_gate(scope_module: ModuleType, result: str) -> None:
    with pytest.raises(SystemExit, match="Change detection"):
        scope_module.quality_gate({"changes": {"result": result}})


def test_missing_scope_cannot_pass_gate(scope_module: ModuleType) -> None:
    with pytest.raises(SystemExit, match="Missing or invalid scope"):
        scope_module.quality_gate({"changes": {"result": "success", "outputs": {}}})
