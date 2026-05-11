from __future__ import annotations

from dataclasses import dataclass

from harnex_verify.models import ConventionSummary, VerificationCriterion, VerifyIntent
from harnex_verify.test_writer import build_test_writer_prompt, write_tests_with_agent


@dataclass(frozen=True)
class FakeAgentResult:
    exit_code: int = 0
    stdout: str = "ok"
    stderr: str = ""


def test_harnex_cli에_전달하는_프롬프트는_테스트_명세_규칙을_포함한다():
    # Given: 테스트 작성 에이전트가 따라야 할 검증 기준이 있다.
    intent = VerifyIntent(
        user_prompt="결제 최소 금액 테스트해줘",
        target_summary="결제 검증",
    )
    criteria = [
        VerificationCriterion(
            id="payment-minimum",
            description="결제 금액은 100원 이상이어야 한다.",
            threshold="amount >= 100",
            expected="100원 미만은 거부된다.",
            failure_means="프로덕션 결제 검증 코드가 최소 금액 명세를 만족하지 못한다.",
        )
    ]

    # When: harnex-cli에 넘길 테스트 작성 프롬프트를 생성한다.
    prompt = build_test_writer_prompt(intent, criteria, ConventionSummary())

    # Then: 프로덕션 수정 금지와 한글 Given/When/Then, 임계값 기준이 모두 들어가야 한다.
    assert "프로덕션 코드는 절대로 수정하지 마" in prompt
    assert "Given/When/Then 한글 주석" in prompt
    assert "amount >= 100" in prompt
    assert "기준을 통과하지 못하는 테스트를 억지로 완화하거나 삭제하지 마" in prompt


def test_테스트_작성은_격리_작업공간을_project_root로_전달한다(tmp_path):
    # Given: harnex-cli runner를 대체하는 fake runner가 호출 인자를 기록한다.
    calls = []

    def fake_runner(prompt, *, agent=None, project_root=None):
        calls.append({"prompt": prompt, "agent": agent, "project_root": project_root})
        return FakeAgentResult()

    intent = VerifyIntent(user_prompt="이 부분 테스트해줘", target_summary="최근 변경")

    # When: 테스트 작성을 요청한다.
    result = write_tests_with_agent(
        tmp_path,
        intent,
        [],
        ConventionSummary(),
        agent="codex",
        runner=fake_runner,
    )

    # Then: 원본이 아닌 전달받은 격리 작업공간과 선택 에이전트가 harnex-cli로 넘어가야 한다.
    assert result.exit_code == 0
    assert calls[0]["agent"] == "codex"
    assert calls[0]["project_root"] == tmp_path
