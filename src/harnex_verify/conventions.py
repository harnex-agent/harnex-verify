"""Existing test convention inspection."""

from __future__ import annotations

import re
from pathlib import Path

from harnex_verify.models import ConventionSummary

_KOREAN_PATTERN = re.compile(r"[가-힣]")
_TEST_GLOBS = ("test_*.py", "*_test.py", "*.test.ts", "*.test.tsx", "*.spec.ts", "*.spec.tsx")


def inspect_conventions(project_root: Path | str, sample_limit: int = 12) -> ConventionSummary:
    root = Path(project_root).resolve()
    files = _find_test_files(root, sample_limit)
    notes: list[str] = []
    uses_korean = False
    uses_gwt = False

    for path in files:
        text = path.read_text(encoding="utf-8", errors="ignore")
        uses_korean = uses_korean or bool(_KOREAN_PATTERN.search(text))
        lowered = text.lower()
        uses_gwt = uses_gwt or all(token in lowered for token in ("given", "when", "then"))

    if not files:
        notes.append("기존 테스트 파일을 찾지 못했다.")
    if uses_korean:
        notes.append("기존 테스트에서 한글 설명을 사용한다.")
    if uses_gwt:
        notes.append("기존 테스트에서 Given/When/Then 구조를 사용한다.")

    return ConventionSummary(
        sampled_files=[path.relative_to(root).as_posix() for path in files],
        uses_korean_names=uses_korean,
        uses_given_when_then=uses_gwt,
        notes=notes,
    )


def _find_test_files(root: Path, sample_limit: int) -> list[Path]:
    seen: dict[str, Path] = {}
    for pattern in _TEST_GLOBS:
        for path in root.rglob(pattern):
            if _should_skip(path):
                continue
            seen[path.as_posix()] = path
            if len(seen) >= sample_limit:
                return list(seen.values())
    return list(seen.values())


def _should_skip(path: Path) -> bool:
    skip_parts = {".git", ".venv", "venv", "node_modules", ".codex", ".harnex", "__pycache__"}
    return any(part in skip_parts for part in path.parts)
