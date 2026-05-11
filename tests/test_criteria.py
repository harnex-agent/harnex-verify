from __future__ import annotations

import json

from harnex_verify.criteria import derive_criteria, load_criteria_file
from harnex_verify.models import LoadedRequirements


def test_기준_파일의_명시적_임계값을_검증_기준으로_보존한다(tmp_path):
    # Given: 요구사항별 통과 기준과 실패 의미가 JSON 파일에 명확히 적혀 있다.
    criteria_file = tmp_path / "criteria.json"
    criteria_file.write_text(
        json.dumps(
            {
                "verification_criteria": [
                    {
                        "id": "score-boundary",
                        "description": "점수는 80점 이상이어야 한다.",
                        "threshold": "score >= 80",
                        "failure_means": "프로덕션 채점 로직이 합격 기준을 만족하지 못한다.",
                    }
                ]
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )

    # When: 기준 파일을 harnex-verify 내부 모델로 읽는다.
    criteria = load_criteria_file(criteria_file)

    # Then: 임계값과 실패 의미가 손실되지 않아 테스트의 판정 기준이 분명해야 한다.
    assert criteria[0].id == "score-boundary"
    assert criteria[0].threshold == "score >= 80"
    assert criteria[0].failure_means == "프로덕션 채점 로직이 합격 기준을 만족하지 못한다."
    assert criteria[0].missing_threshold is False


def test_숫자_없는_요구사항은_임계값_누락_상태로_표시한다():
    # Given: 사용자의 요구사항이 정성적 설명만 있고 명시적인 숫자 기준이 없다.
    requirements = LoadedRequirements(
        summary="로그인 실패 메시지",
        text="비밀번호가 틀리면 사용자가 이해할 수 있는 오류를 보여준다.",
    )

    # When: 요구사항에서 테스트 기준을 자동 도출한다.
    criteria = derive_criteria(requirements, "로그인 실패를 테스트해줘")

    # Then: 임의 기준으로 통과 처리하지 않고 기준 보강 필요 상태를 남겨야 한다.
    assert criteria[0].description == "비밀번호가 틀리면 사용자가 이해할 수 있는 오류를 보여준다."
    assert criteria[0].threshold is None
    assert criteria[0].missing_threshold is True
