"""Project inspection and test command detection."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from harnex_verify.models import ProjectInspection


def inspect_project(project_root: Path | str) -> ProjectInspection:
    root = Path(project_root).resolve()
    has_python_markers = (
        (root / "pyproject.toml").exists()
        or (root / "pytest.ini").exists()
        or (root / "tests").exists()
    )
    if has_python_markers:
        return _inspect_python(root)
    if (root / "package.json").exists():
        return _inspect_node(root)
    if (root / "Cargo.toml").exists():
        return ProjectInspection(
            project_root=root,
            language="rust",
            package_manager="cargo",
            test_framework="cargo-test",
            test_command=["cargo", "test"],
        )
    return ProjectInspection(
        project_root=root,
        language="unknown",
        package_manager=None,
        test_framework=None,
        test_command=[],
    )


def _inspect_python(root: Path) -> ProjectInspection:
    command = [sys.executable, "-m", "pytest"]
    package_manager = None
    if (root / "uv.lock").exists():
        package_manager = "uv"
        command = ["uv", "run", "pytest"]
    elif (root / "poetry.lock").exists():
        package_manager = "poetry"
        command = ["poetry", "run", "pytest"]
    elif (root / "pyproject.toml").exists():
        package_manager = "python"

    return ProjectInspection(
        project_root=root,
        language="python",
        package_manager=package_manager,
        test_framework="pytest",
        test_command=command,
    )


def _inspect_node(root: Path) -> ProjectInspection:
    package_json = json.loads((root / "package.json").read_text(encoding="utf-8"))
    scripts = package_json.get("scripts", {})
    if isinstance(scripts, dict) and "test" in scripts:
        command = ["npm", "test"]
        framework = "npm-test"
    else:
        command = []
        framework = None
    return ProjectInspection(
        project_root=root,
        language="node",
        package_manager="npm",
        test_framework=framework,
        test_command=command,
    )
