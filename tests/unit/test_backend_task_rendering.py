"""Exercise the production CD renderer without credentials or AWS calls."""

from __future__ import annotations

import copy
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest

SOURCE = Path(__file__).resolve().parents[2] / ".github/scripts/render_backend_task_definition.py"
ORIGINS = ["https://d2d2u4ttuwfwlz.cloudfront.net", "https://oiap.vora-technologies.com"]


@pytest.fixture
def renderer() -> ModuleType:
    spec = importlib.util.spec_from_file_location("task_renderer", SOURCE)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def raw_task() -> dict[str, Any]:
    return {
        "family": "oiap-backend-task",
        "revision": 21,
        "taskDefinitionArn": "synthetic-task-arn",
        "status": "ACTIVE",
        "executionRoleArn": "synthetic-execution-role",
        "networkMode": "awsvpc",
        "cpu": "256",
        "memory": "512",
        "containerDefinitions": [
            {
                "name": "Main", "image": "old-image",
                "environment": [
                    {"name": "APP_ENV", "value": "production"},
                    {"name": "CORS_ORIGINS", "value": json.dumps(ORIGINS[:1])},
                    {"name": "AUTH_COOKIE_SECURE", "value": "true"},
                ],
                "secrets": [{"name": "DB_PASSWORD", "valueFrom": "synthetic-secret-arn"}],
                "portMappings": [{"containerPort": 8000}],
                "logConfiguration": {"logDriver": "awslogs"},
            },
            {"name": "sidecar", "image": "sidecar-image", "environment": [
                {"name": "CORS_ORIGINS", "value": "sidecar-owned"},
            ]},
        ],
    }


@pytest.mark.parametrize("existing", ["old", "missing", "duplicate", "current"])
def test_render_preserves_everything_except_approved_fields(
    renderer: ModuleType, raw_task: dict[str, Any], existing: str,
) -> None:
    env = raw_task["containerDefinitions"][0]["environment"]
    if existing == "missing":
        env[:] = [e for e in env if e["name"] != "CORS_ORIGINS"]
    elif existing == "duplicate":
        env.append({"name": "CORS_ORIGINS", "value": "[]"})
    elif existing == "current":
        env[1]["value"] = json.dumps(ORIGINS)
    original = copy.deepcopy(raw_task)
    expected = copy.deepcopy(raw_task)
    for field in renderer.SERVER_MANAGED_FIELDS:
        expected.pop(field, None)
    expected["containerDefinitions"][0]["image"] = "new-image"
    expected["containerDefinitions"][0]["environment"] = [
        e for e in env if e["name"] != "CORS_ORIGINS"
    ] + [{"name": "CORS_ORIGINS", "value": json.dumps(ORIGINS)}]
    rendered = renderer.render_task_definition(raw_task, "Main", "new-image")
    assert rendered == expected
    assert raw_task == original
    assert renderer.render_task_definition(rendered, "Main", "new-image") == rendered


@pytest.mark.parametrize("count", [0, 2])
def test_rejects_missing_or_ambiguous_container(
    renderer: ModuleType, raw_task: dict[str, Any], count: int,
) -> None:
    raw_task["containerDefinitions"] = [raw_task["containerDefinitions"][0]] * count
    with pytest.raises(ValueError, match="exactly one"):
        renderer.render_task_definition(raw_task, "Main", "new-image")


def test_rejects_secret_backed_cors(renderer: ModuleType, raw_task: dict[str, Any]) -> None:
    raw_task["containerDefinitions"][0]["secrets"].append(
        {"name": "CORS_ORIGINS", "valueFrom": "synthetic-secret-arn"}
    )
    with pytest.raises(ValueError, match="secret-backed"):
        renderer.render_task_definition(raw_task, "Main", "new-image")


@pytest.mark.parametrize("field", ["environment", "secrets", "executionRoleArn", "sidecar"])
def test_guard_rejects_unrelated_changes(
    renderer: ModuleType, raw_task: dict[str, Any], field: str,
) -> None:
    current = {k: v for k, v in raw_task.items() if k not in renderer.SERVER_MANAGED_FIELDS}
    rendered = renderer.render_task_definition(raw_task, "Main", "new-image")
    if field in {"environment", "secrets"}:
        rendered["containerDefinitions"][0][field][0]["name"] = "tampered"
    elif field == "sidecar":
        rendered["containerDefinitions"][1]["image"] = "tampered"
    else:
        rendered[field] = "tampered"
    with pytest.raises(ValueError, match="beyond"):
        renderer.verify_allowed_changes(current, rendered, "Main", "new-image")


def test_cli_writes_registerable_task_without_printing_environment(
    raw_task: dict[str, Any], tmp_path: Path,
) -> None:
    source = tmp_path / "raw.json"
    output = tmp_path / "rendered.json"
    source.write_text(json.dumps(raw_task))
    result = subprocess.run(
        [sys.executable, str(SOURCE), "--input", str(source), "--output", str(output),
         "--container", "Main", "--image", "new-image"],
        check=True, capture_output=True, text=True,
    )
    task = json.loads(output.read_text())
    assert "taskDefinitionArn" not in task
    assert task["containerDefinitions"][0]["environment"][-1] == {
        "name": "CORS_ORIGINS", "value": json.dumps(ORIGINS),
    }
    assert "synthetic-secret-arn" not in result.stdout + result.stderr

