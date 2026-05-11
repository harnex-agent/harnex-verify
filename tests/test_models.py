from __future__ import annotations

from harnex_verify.models import (
    AgentAssets,
    FailedTest,
    VerificationCriterion,
    VerifyResult,
)


def test_verify_result는_실패_테스트와_기준을_json_계약으로_직렬화한다(tmp_path):
    # Given: 기준을 통과하지 못한 테스트가 있는 검증 결과 모델이 있다.
    result = VerifyResult(
        session_id="s1",
        status="failed",
        project_root=tmp_path,
        workspace_root=tmp_path / "workspace",
        requirements_summary="결제 요구사항",
        user_prompt="결제 테스트해줘",
        target_summary="결제 검증",
        verification_criteria=[
            VerificationCriterion(
                id="payment-minimum",
                description="결제 금액은 100원 이상이어야 한다.",
                threshold="amount >= 100",
                failure_means="프로덕션 결제 코드가 최소 금액 기준을 만족하지 못한다.",
            )
        ],
        agent_assets=AgentAssets(
            session_skill="skill",
            session_rules="rules",
            persistent_rule_suggestions="suggestions",
        ),
        failed_tests=[
            FailedTest(
                node_id="tests/test_payment.py::test_최소_금액을_검증한다",
                expected="100원 미만은 거부된다.",
                actual="50원이 승인되었다.",
            )
        ],
        markdown_report="## 검증 결과\n",
    )

    # When: GUI가 사용할 JSON 형태로 직렬화한다.
    payload = result.model_dump(mode="json")

    # Then: 실패 테스트와 기준 정보가 누락되지 않아야 한다.
    assert payload["schema_version"] == "1"
    assert payload["failed_tests"][0]["judgement"] == "production_code_does_not_satisfy_spec"
    assert payload["verification_criteria"][0]["threshold"] == "amount >= 100"
