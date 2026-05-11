"""Detect and reject production-code writes."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from pathlib import Path

from harnex_verify.models import ProductionWriteViolation, TestChange
from harnex_verify.workspace import is_allowed_test_artifact

_SKIP_DIRS = {
    ".git",
    ".hg",
    ".svn",
    ".pytest_cache",
    ".ruff_cache",
    ".mypy_cache",
    ".venv",
    "venv",
    "node_modules",
    "__pycache__",
}

FileSnapshot = dict[str, str]


def snapshot_files(root: Path | str) -> FileSnapshot:
    base = Path(root).resolve()
    snapshot: FileSnapshot = {}
    for path in sorted(base.rglob("*")):
        if not path.is_file() or _should_skip(path):
            continue
        relative = path.relative_to(base).as_posix()
        snapshot[relative] = _fingerprint(path)
    return snapshot


def diff_snapshots(before: Mapping[str, str], after: Mapping[str, str]) -> list[TestChange]:
    changes: list[TestChange] = []
    before_paths = set(before)
    after_paths = set(after)

    for path in sorted(after_paths - before_paths):
        changes.append(TestChange(path=path, change_type="created"))
    for path in sorted(before_paths - after_paths):
        changes.append(TestChange(path=path, change_type="deleted"))
    for path in sorted(before_paths & after_paths):
        if before[path] != after[path]:
            changes.append(TestChange(path=path, change_type="modified"))
    return changes


def allowed_test_changes(changes: list[TestChange]) -> list[TestChange]:
    return [change for change in changes if is_allowed_test_artifact(change.path)]


def production_write_violations(changes: list[TestChange]) -> list[ProductionWriteViolation]:
    violations: list[ProductionWriteViolation] = []
    for change in changes:
        if is_allowed_test_artifact(change.path):
            continue
        violations.append(
            ProductionWriteViolation(path=change.path, change_type=change.change_type)
        )
    return violations


def _fingerprint(path: Path) -> str:
    if path.is_symlink():
        return "symlink:" + str(path.readlink())
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _should_skip(path: Path) -> bool:
    return any(part in _SKIP_DIRS for part in path.parts)
