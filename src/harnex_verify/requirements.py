"""Requirement file loading."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from harnex_verify.models import LoadedRequirements


def load_requirements(path: Path | str | None) -> LoadedRequirements:
    if path is None:
        return LoadedRequirements(summary="요구사항 파일이 제공되지 않았다.", text="")

    resolved = Path(path).expanduser().resolve()
    text = resolved.read_text(encoding="utf-8")
    if resolved.suffix.lower() == ".json":
        return _load_json_requirements(resolved, text)
    return LoadedRequirements(summary=_first_non_empty_line(text), text=text, source_path=resolved)


def _load_json_requirements(path: Path, text: str) -> LoadedRequirements:
    data = json.loads(text)
    summary = _string_value(
        data,
        "summary",
        "requirements_summary",
        "final_summary",
        "title",
    )
    body = _collect_requirement_text(data)
    return LoadedRequirements(
        summary=summary or _first_non_empty_line(body) or "JSON 요구사항",
        text=body or text,
        source_path=path,
    )


def _collect_requirement_text(value: Any) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        return "\n".join(_collect_requirement_text(item) for item in value if item is not None)
    if isinstance(value, dict):
        preferred_keys = (
            "requirements",
            "final_requirements",
            "acceptance_criteria",
            "answers",
            "summary",
            "description",
        )
        collected: list[str] = []
        for key in preferred_keys:
            if key in value:
                collected.append(_collect_requirement_text(value[key]))
        if collected:
            return "\n".join(item for item in collected if item)
        return "\n".join(_collect_requirement_text(item) for item in value.values())
    return str(value) if value is not None else ""


def _string_value(data: Any, *keys: str) -> str:
    if not isinstance(data, dict):
        return ""
    for key in keys:
        value = data.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()
    return ""


def _first_non_empty_line(text: str) -> str:
    for line in text.splitlines():
        stripped = line.strip(" #\t")
        if stripped:
            return stripped
    return ""
