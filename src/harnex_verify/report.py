"""Markdown report rendering."""

from __future__ import annotations

from harnex_verify.models import VerifyResult


def render_markdown_report(result: VerifyResult) -> str:
    lines = [
        "## 검증 결과",
        "",
        f"- 상태: {result.status}",
        f"- 사용자 요청: {result.user_prompt}",
        f"- 검증 대상: {result.target_summary}",
        "",
        "## 테스트 기준",
    ]
    for criterion in result.verification_criteria:
        lines.append(f"- {criterion.id}: {criterion.description}")
        lines.append(f"  - 기준/임계값: {criterion.threshold or '명시 기준 없음'}")
        lines.append(f"  - 실패 의미: {criterion.failure_means}")

    if result.production_write_violations:
        lines.extend(["", "## 프로덕션 코드 수정 위반"])
        for violation in result.production_write_violations:
            lines.append(f"- {violation.path}: {violation.change_type}")

    if result.failed_tests:
        lines.extend(["", "## 실패한 테스트"])
        for failed in result.failed_tests:
            lines.append(f"- {failed.node_id}")
            lines.append(f"  - 기대: {failed.expected}")
            lines.append(f"  - 실제: {failed.actual}")
            lines.append(f"  - 판정: {failed.judgement}")

    if result.test_changes:
        lines.extend(["", "## 테스트 코드 변경"])
        for change in result.test_changes:
            lines.append(f"- {change.path}: {change.change_type}")

    if result.findings:
        lines.extend(["", "## 발견 사항"])
        for finding in result.findings:
            lines.append(f"- {finding.type}: {finding.message}")

    return "\n".join(lines) + "\n"
