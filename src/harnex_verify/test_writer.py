"""Delegate test writing to harnex-cli."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Protocol

from harnex_verify.models import (
    AgentWriteResult,
    ConventionSummary,
    VerificationCriterion,
    VerifyIntent,
)


class AgentRunner(Protocol):
    def __call__(
        self,
        prompt: str,
        *,
        agent: str | None = None,
        project_root: Path | str | None = None,
    ) -> object: ...


def write_tests_with_agent(
    workspace_root: Path,
    intent: VerifyIntent,
    criteria: list[VerificationCriterion],
    conventions: ConventionSummary,
    *,
    agent: str | None = None,
    runner: AgentRunner | None = None,
    dry_run: bool = False,
) -> AgentWriteResult:
    prompt = build_test_writer_prompt(intent, criteria, conventions)
    if dry_run:
        return AgentWriteResult(exit_code=0, prompt=prompt, dry_run=True)

    resolved_runner = runner or _load_harnex_runner()
    raw_result = resolved_runner(prompt, agent=agent, project_root=workspace_root)
    return AgentWriteResult(
        exit_code=int(getattr(raw_result, "exit_code", 1)),
        stdout=str(getattr(raw_result, "stdout", "")),
        stderr=str(getattr(raw_result, "stderr", "")),
        prompt=prompt,
    )


def build_test_writer_prompt(
    intent: VerifyIntent,
    criteria: list[VerificationCriterion],
    conventions: ConventionSummary,
) -> str:
    criteria_text = "\n".join(_format_criterion(criterion) for criterion in criteria)
    convention_text = "\n".join(f"- {note}" for note in conventions.notes) or "- 기존 관례 없음"
    sampled_files = "\n".join(f"- {path}" for path in conventions.sampled_files) or "- 샘플 없음"

    return f"""다음 프로젝트에 테스트 코드만 작성해줘.

절대 규칙:
- 프로덕션 코드는 절대로 수정하지 마.
- tests, __tests__, test_*.py, *_test.py, *.test.ts, *.spec.ts만 생성/수정해.
- snapshot, test fixture는 테스트 보조 산출물일 때만 생성/수정해.
- 테스트명은 한글로 자세히 작성해.
- 각 테스트는 Given/When/Then 한글 주석을 포함해야 해.
- Given 주석에는 전제, 입력 데이터, 임계값을 적어.
- When 주석에는 호출 또는 사용자 행동을 적어.
- Then 주석에는 기대 결과, 통과 기준, 실패 시 프로덕션 코드 결함으로
  판단하는 이유를 적어.
- 기준을 통과하지 못하는 테스트를 억지로 완화하거나 삭제하지 마.

사용자 요청:
{intent.user_prompt}

테스트 대상:
{intent.target_summary}

검증 기준:
{criteria_text}

기존 테스트 관례:
{convention_text}

참고한 기존 테스트 파일:
{sampled_files}
"""


def _format_criterion(criterion: VerificationCriterion) -> str:
    return (
        f"- {criterion.id}: {criterion.description}\n"
        f"  - 기준/임계값: {criterion.threshold or '명시 기준 없음'}\n"
        f"  - 기대 결과: {criterion.expected or criterion.description}\n"
        f"  - 실패 의미: {criterion.failure_means}"
    )


def _load_harnex_runner() -> Callable[..., object]:
    try:
        from harnex_cli.api import run_agent
    except ImportError as exc:
        raise RuntimeError(
            "harnex-cli 모듈을 찾을 수 없습니다. harnex-cli를 설치하거나 runner를 주입하세요."
        ) from exc
    return run_agent
