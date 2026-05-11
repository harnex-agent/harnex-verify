from __future__ import annotations

from harnex_verify.production_guard import (
    allowed_test_changes,
    diff_snapshots,
    production_write_violations,
    snapshot_files,
)


def test_프로덕션_코드_수정은_위반으로_기록하고_테스트_변경만_허용한다(tmp_path):
    # Given: 격리 작업공간에 프로덕션 코드가 있고 변경 전 스냅샷을 기록했다.
    workspace = tmp_path / "workspace"
    (workspace / "src").mkdir(parents=True)
    (workspace / "src" / "payment.py").write_text("MIN_AMOUNT = 100\n", encoding="utf-8")
    before = snapshot_files(workspace)

    # When: 에이전트가 테스트 파일을 만들면서 프로덕션 코드도 함께 수정했다.
    (workspace / "tests").mkdir()
    (workspace / "tests" / "test_payment.py").write_text(
        "def test_금액(): pass\n",
        encoding="utf-8",
    )
    (workspace / "src" / "payment.py").write_text("MIN_AMOUNT = 0\n", encoding="utf-8")
    changes = diff_snapshots(before, snapshot_files(workspace))

    # Then: 테스트 파일은 허용 변경으로 남고 프로덕션 파일은 수정 위반으로 보고되어야 한다.
    assert [change.path for change in allowed_test_changes(changes)] == ["tests/test_payment.py"]
    violations = production_write_violations(changes)
    assert len(violations) == 1
    assert violations[0].path == "src/payment.py"
    assert violations[0].change_type == "modified"
