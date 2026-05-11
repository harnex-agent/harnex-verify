"""Isolated verification workspace management."""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from pathlib import Path

from harnex_verify.models import TestChange

_IGNORED_DIRS = {
    ".git",
    ".hg",
    ".svn",
    ".codex",
    ".harnex",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
}


@dataclass(frozen=True)
class VerificationWorkspace:
    source_root: Path
    workspace_root: Path


def create_isolated_workspace(
    project_root: Path | str,
    output_dir: Path | str,
) -> VerificationWorkspace:
    source_root = Path(project_root).resolve()
    workspace_root = Path(output_dir).resolve() / "workspace"
    if workspace_root.exists():
        shutil.rmtree(workspace_root)
    workspace_root.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source_root, workspace_root, ignore=_copy_ignore)
    return VerificationWorkspace(source_root=source_root, workspace_root=workspace_root)


def apply_allowed_test_changes(
    workspace: VerificationWorkspace,
    test_changes: list[TestChange],
) -> None:
    for change in test_changes:
        relative_path = Path(change.path)
        if not is_allowed_test_artifact(relative_path):
            raise ValueError(f"Refusing to apply non-test change: {change.path}")

        source = workspace.workspace_root / relative_path
        destination = workspace.source_root / relative_path
        if change.change_type == "deleted":
            if destination.exists():
                destination.unlink()
            continue

        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)


def is_allowed_test_artifact(relative_path: Path | str) -> bool:
    path = Path(relative_path)
    if path.is_absolute() or ".." in path.parts:
        return False

    parts = set(path.parts)
    name = path.name
    suffixes = "".join(path.suffixes)

    if not path.parts:
        return False
    if path.parts[0] in {"tests", "test"}:
        return True
    if "__tests__" in parts or "__snapshots__" in parts or "snapshots" in parts:
        return True
    if "fixtures" in parts and ("tests" in parts or "__tests__" in parts):
        return True
    if name.startswith("test_") and path.suffix == ".py":
        return True
    if name.endswith("_test.py"):
        return True
    if suffixes.endswith((".test.ts", ".test.tsx", ".spec.ts", ".spec.tsx")):
        return True
    return False


def _copy_ignore(directory: str, names: list[str]) -> set[str]:
    ignored = set()
    for name in names:
        if name in _IGNORED_DIRS:
            ignored.add(name)
    return ignored
