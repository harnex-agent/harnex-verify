"""Session-local agent instructions."""

from __future__ import annotations

from pathlib import Path

from harnex_verify.models import AgentAssets, ConventionSummary, VerificationCriterion, VerifyIntent


def build_agent_assets(
    intent: VerifyIntent,
    criteria: list[VerificationCriterion],
    conventions: ConventionSummary,
    output_dir: Path | None = None,
    write_files: bool = False,
) -> AgentAssets:
    skill = _build_session_skill(intent, criteria, conventions)
    rules = _build_session_rules(criteria)
    suggestions = _build_rule_suggestions(criteria)

    skill_path = rules_path = suggestions_path = None
    if write_files and output_dir is not None:
        output_dir.mkdir(parents=True, exist_ok=True)
        skill_path = output_dir / "verify-skill.md"
        rules_path = output_dir / "verify-rules.md"
        suggestions_path = output_dir / "rule-suggestions.md"
        skill_path.write_text(skill, encoding="utf-8")
        rules_path.write_text(rules, encoding="utf-8")
        suggestions_path.write_text(suggestions, encoding="utf-8")

    return AgentAssets(
        session_skill_path=skill_path,
        session_rules_path=rules_path,
        persistent_rule_suggestions_path=suggestions_path,
        session_skill=skill,
        session_rules=rules,
        persistent_rule_suggestions=suggestions,
    )


def _build_session_skill(
    intent: VerifyIntent,
    criteria: list[VerificationCriterion],
    conventions: ConventionSummary,
) -> str:
    criteria_text = "\n".join(
        f"- {criterion.id}: {criterion.description}"
        f" / 기준: {criterion.threshold or '명시 기준 없음'}"
        for criterion in criteria
    )
    convention_notes = "\n".join(f"- {note}" for note in conventions.notes) or "- 기존 관례 없음"
    return f"""# harnex-verify session skill

## 검증 대상

- 사용자 요청: {intent.user_prompt}
- 대상 요약: {intent.target_summary}

## 반드시 지킬 규칙

- 프로덕션 코드는 절대로 수정하지 않는다.
- 테스트 파일, 테스트 fixture, snapshot만 작성하거나 수정한다.
- 모든 테스트명은 한글로 의도를 드러낸다.
- 각 테스트는 Given/When/Then 한글 주석을 포함한다.
- Then 주석에는 통과 기준과 실패 시 프로덕션 코드 결함으로 판단하는 이유를 적는다.
- 테스트 기준이나 임계값이 모호하면 임의로 통과시키지 말고
  테스트 이름과 주석에 그 모호함을 드러낸다.

## 검증 기준

{criteria_text}

## 기존 테스트 관례

{convention_notes}
"""


def _build_session_rules(criteria: list[VerificationCriterion]) -> str:
    lines = [
        "# harnex-verify session rules",
        "",
        "- 금지: 프로덕션 코드 수정",
        "- 허용: tests, __tests__, test_*.py, *_test.py, *.test.ts, *.spec.ts",
        "- 허용: snapshot, test fixture",
        "- 실패 테스트는 프로덕션 코드가 명세를 만족하지 못한 증거로 취급",
        "",
        "## Criteria",
    ]
    for criterion in criteria:
        lines.append(
            f"- {criterion.id}: {criterion.description}"
            f" / threshold={criterion.threshold or 'missing'}"
        )
    return "\n".join(lines) + "\n"


def _build_rule_suggestions(criteria: list[VerificationCriterion]) -> str:
    missing = [criterion.id for criterion in criteria if criterion.missing_threshold]
    lines = [
        "# rule suggestions",
        "",
        "- 테스트 코드는 한글 테스트명과 Given/When/Then 한글 주석을 기본으로 작성한다.",
        "- 수치 기준이 있는 요구사항은 테스트 안에 임계값을 명시한다.",
    ]
    if missing:
        lines.append(f"- 기준 보강 필요: {', '.join(missing)}")
    return "\n".join(lines) + "\n"
