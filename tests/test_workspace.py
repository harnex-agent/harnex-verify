from __future__ import annotations

import pytest

from harnex_verify.models import TestChange
from harnex_verify.workspace import (
    apply_allowed_test_changes,
    create_isolated_workspace,
    is_allowed_test_artifact,
)


def test_격리_작업공간은_codex와_harnex_산출물을_복사하지_않는다(tmp_path):
    # Given: 원본 프로젝트에 프로덕션 코드와 검증 산출물 디렉터리가 함께 존재한다.
    project = tmp_path / "project"
    (project / "src").mkdir(parents=True)
    (project / "src" / "app.py").write_text("VALUE = 1\n", encoding="utf-8")
    (project / ".codex" / "worktree").mkdir(parents=True)
    (project / ".codex" / "worktree" / "ignored.py").write_text("x = 1\n", encoding="utf-8")
    (project / ".harnex" / "sessions").mkdir(parents=True)
    (project / ".harnex" / "sessions" / "ignored.json").write_text("{}", encoding="utf-8")

    # When: harnex-cli가 사용할 격리 검증 작업공간을 만든다.
    workspace = create_isolated_workspace(project, tmp_path / "out")

    # Then: 프로덕션 코드는 복사되지만 재귀 위험이 있는 검증 산출물은 제외되어야 한다.
    assert (workspace.workspace_root / "src" / "app.py").exists()
    assert not (workspace.workspace_root / ".codex").exists()
    assert not (workspace.workspace_root / ".harnex").exists()


def test_원본에는_허용된_테스트_변경만_반영한다(tmp_path):
    # Given: 격리 작업공간에 새 테스트 파일이 생성되었다.
    project = tmp_path / "project"
    project.mkdir()
    workspace = create_isolated_workspace(project, tmp_path / "out")
    test_file = workspace.workspace_root / "tests" / "test_app.py"
    test_file.parent.mkdir(parents=True)
    test_file.write_text("def test_예시():\n    assert True\n", encoding="utf-8")

    # When: 허용된 테스트 변경만 원본 프로젝트에 반영한다.
    apply_allowed_test_changes(
        workspace,
        [TestChange(path="tests/test_app.py", change_type="created")],
    )

    # Then: 원본에는 테스트 파일이 생기고, 프로덕션 경로 반영 시도는 거부되어야 한다.
    assert (project / "tests" / "test_app.py").exists()
    with pytest.raises(ValueError):
        apply_allowed_test_changes(
            workspace,
            [TestChange(path="src/app.py", change_type="modified")],
        )


def test_테스트_파일_경로만_허용된_산출물로_판정한다():
    # Given: 테스트 경로와 프로덕션 경로 후보가 섞여 있다.
    # When: 각 경로가 테스트 산출물인지 검사한다.
    # Then: tests 계열만 허용하고 src 계열은 프로덕션 코드로 보아야 한다.
    assert is_allowed_test_artifact("tests/test_payment.py") is True
    assert is_allowed_test_artifact("__tests__/payment.test.ts") is True
    assert is_allowed_test_artifact("src/payment.py") is False
