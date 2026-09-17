"""Render production releases locally; AWS registration remains owned by CD."""

from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path
from typing import Any, cast

# Explicit transition allowlist, shared by CORS middleware and CSRF origin checks.
PRODUCTION_CORS_ORIGINS = (
    "https://d2d2u4ttuwfwlz.cloudfront.net",
    "https://oiap.vora-technologies.com",
)
SERVER_MANAGED_FIELDS = (
    "taskDefinitionArn", "revision", "status", "requiresAttributes",
    "compatibilities", "registeredAt", "registeredBy", "deregisteredAt",
)


def target_container(task: dict[str, Any], name: str) -> dict[str, Any]:
    matches = [item for item in task["containerDefinitions"] if item["name"] == name]
    if len(matches) != 1:
        raise ValueError("Expected exactly one deployment target container")
    return cast(dict[str, Any], matches[0])


def verify_allowed_changes(
    current: dict[str, Any], rendered: dict[str, Any], name: str, image: str,
) -> None:
    """Fail closed if anything beyond the target image and CORS setting changes."""
    target = target_container(rendered, name)
    expected_cors = [{"name": "CORS_ORIGINS", "value": json.dumps(PRODUCTION_CORS_ORIGINS)}]
    actual_cors = [e for e in target.get("environment", []) if e["name"] == "CORS_ORIGINS"]
    if target["image"] != image or actual_cors != expected_cors:
        raise ValueError("Rendered image or production origin allowlist is incorrect")

    def unchanged_fields(task: dict[str, Any]) -> dict[str, Any]:
        result = copy.deepcopy(task)
        container = target_container(result, name)
        container.pop("image", None)
        remaining = [e for e in container.get("environment", []) if e["name"] != "CORS_ORIGINS"]
        if remaining:
            container["environment"] = remaining
        else:
            container.pop("environment", None)
        return result

    if unchanged_fields(current) != unchanged_fields(rendered):
        raise ValueError("Task definition changed beyond the target image and CORS_ORIGINS")


def render_task_definition(raw: dict[str, Any], name: str, image: str) -> dict[str, Any]:
    current = {key: value for key, value in raw.items() if key not in SERVER_MANAGED_FIELDS}
    rendered = copy.deepcopy(current)
    container = target_container(rendered, name)
    if any(secret["name"] == "CORS_ORIGINS" for secret in container.get("secrets", [])):
        raise ValueError("CORS_ORIGINS is secret-backed; review ownership before deployment")
    container["image"] = image
    container["environment"] = [
        entry for entry in container.get("environment", []) if entry["name"] != "CORS_ORIGINS"
    ] + [{"name": "CORS_ORIGINS", "value": json.dumps(PRODUCTION_CORS_ORIGINS)}]
    verify_allowed_changes(current, rendered, name, image)
    return rendered


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--container", required=True)
    parser.add_argument("--image", required=True)
    args = parser.parse_args()
    rendered = render_task_definition(
        json.loads(args.input.read_text()), args.container, args.image,
    )
    args.output.write_text(json.dumps(rendered, indent=2) + "\n")
    print("Verified: only the target image and CORS_ORIGINS changed; other settings preserved.")


if __name__ == "__main__":
    main()
