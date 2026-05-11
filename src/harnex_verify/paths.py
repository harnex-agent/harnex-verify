"""Path validation helpers."""

from __future__ import annotations

from pathlib import Path


class PathSafetyError(ValueError):
    """Raised when a path escapes the configured project root."""


def resolve_project_root(project_root: Path | str) -> Path:
    resolved = Path(project_root).expanduser().resolve()
    if not resolved.exists():
        raise PathSafetyError(f"Project root does not exist: {resolved}")
    if not resolved.is_dir():
        raise PathSafetyError(f"Project root is not a directory: {resolved}")
    return resolved


def ensure_within_root(path: Path | str, root: Path | str) -> Path:
    resolved_root = Path(root).expanduser().resolve()
    resolved_path = Path(path).expanduser().resolve()
    try:
        resolved_path.relative_to(resolved_root)
    except ValueError as exc:
        raise PathSafetyError(f"Path escapes project root: {resolved_path}") from exc
    return resolved_path


def relative_posix(path: Path | str, root: Path | str) -> str:
    return ensure_within_root(path, root).relative_to(Path(root).expanduser().resolve()).as_posix()


def default_output_dir(project_root: Path, session_id: str) -> Path:
    return project_root / ".harnex" / "sessions" / session_id
