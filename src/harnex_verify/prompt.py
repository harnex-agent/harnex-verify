"""Prompt normalization."""

from __future__ import annotations

from harnex_verify.models import VerifyIntent


def normalize_prompt(prompt: str, target: str | None = None) -> VerifyIntent:
    cleaned_prompt = " ".join(prompt.strip().split())
    cleaned_target = " ".join(target.strip().split()) if target else None
    target_summary = cleaned_target or cleaned_prompt or "사용자가 지정한 검증 대상"
    return VerifyIntent(
        user_prompt=cleaned_prompt,
        target=cleaned_target,
        target_summary=target_summary,
    )
