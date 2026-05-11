"""Verification criteria derivation."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from harnex_verify.models import LoadedRequirements, VerificationCriterion

_NUMBER_PATTERN = re.compile(r"[-+]?\d+(?:\.\d+)?%?")
DEFAULT_FAILURE_MEANS = (
    "이 기준을 통과하지 못하면 프로덕션 코드가 해당 명세를 만족하지 못한 것이다."
)


def load_or_derive_criteria(
    criteria_file: Path | str | None,
    requirements: LoadedRequirements,
    user_prompt: str,
) -> list[VerificationCriterion]:
    if criteria_file is not None:
        return load_criteria_file(criteria_file)
    return derive_criteria(requirements, user_prompt)


def load_criteria_file(criteria_file: Path | str) -> list[VerificationCriterion]:
    path = Path(criteria_file).expanduser().resolve()
    text = path.read_text(encoding="utf-8")
    if path.suffix.lower() == ".json":
        data = json.loads(text)
        raw_items = data.get("verification_criteria", data.get("criteria", data))
        if isinstance(raw_items, dict):
            raw_items = [raw_items]
        return [
            _criterion_from_mapping(item, index) for index, item in enumerate(raw_items, start=1)
        ]

    return [
        VerificationCriterion(
            id=f"criterion-{index}",
            description=line,
            threshold=_extract_threshold(line),
            expected=line,
            failure_means=DEFAULT_FAILURE_MEANS,
            source=str(path),
            missing_threshold=_extract_threshold(line) is None,
        )
        for index, line in enumerate(_meaningful_lines(text), start=1)
    ]


def derive_criteria(
    requirements: LoadedRequirements,
    user_prompt: str,
) -> list[VerificationCriterion]:
    source_text = requirements.text.strip() or user_prompt.strip()
    lines = _meaningful_lines(source_text)
    if not lines:
        lines = [user_prompt.strip() or "사용자가 요청한 검증 대상이 기대 동작을 만족한다."]

    criteria: list[VerificationCriterion] = []
    for index, line in enumerate(lines, start=1):
        threshold = _extract_threshold(line)
        criteria.append(
            VerificationCriterion(
                id=f"criterion-{index}",
                description=line,
                threshold=threshold,
                expected=line,
                failure_means=(
                    "이 기준을 통과하지 못하면 프로덕션 코드가 요구사항을 만족하지 못한 것이다."
                ),
                source="requirements" if requirements.text else "prompt",
                missing_threshold=threshold is None,
            )
        )
    return criteria


def _criterion_from_mapping(item: Any, index: int) -> VerificationCriterion:
    if not isinstance(item, dict):
        text = str(item)
        threshold = _extract_threshold(text)
        return VerificationCriterion(
            id=f"criterion-{index}",
            description=text,
            threshold=threshold,
            expected=text,
            failure_means=DEFAULT_FAILURE_MEANS,
            source="criteria_file",
            missing_threshold=threshold is None,
        )

    description = str(item.get("description") or item.get("expected") or item.get("id") or "")
    threshold = item.get("threshold") or _extract_threshold(description)
    return VerificationCriterion(
        id=str(item.get("id") or f"criterion-{index}"),
        description=description,
        threshold=str(threshold) if threshold is not None else None,
        expected=str(item["expected"]) if item.get("expected") is not None else description,
        failure_means=str(item.get("failure_means") or DEFAULT_FAILURE_MEANS),
        source=str(item.get("source") or "criteria_file"),
        missing_threshold=bool(item.get("missing_threshold", threshold is None)),
    )


def _meaningful_lines(text: str) -> list[str]:
    lines: list[str] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        line = line.lstrip("-*0123456789. )\t")
        if line:
            lines.append(line)
    return lines


def _extract_threshold(text: str) -> str | None:
    matches = _NUMBER_PATTERN.findall(text)
    if not matches:
        return None
    return "명시된 수치 기준: " + ", ".join(matches)
