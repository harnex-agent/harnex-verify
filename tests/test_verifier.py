from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from harnex_verify.models import VerifyRequest
from harnex_verify.verifier import run_verification


@dataclass(frozen=True)
class FakeAgentResult:
    exit_code: int = 0
    stdout: str = "ok"
    stderr: str = ""


def test_드라이런은_파일을_쓰지_않고_계획_결과만_반환한다(tmp_path):
    # Given: 아직 테스트 파일이 없는 Python 프로젝트가 있다.
    project = tmp_path / "project"
    project.mkdir()
    (project / "pyproject.toml").write_text("[project]\nname = 'sample'\n", encoding="utf-8")

    # When: dry-run으로 검증을 실행한다.
    result = run_verification(
        VerifyRequest(project_root=project, prompt="이 부분 테스트해줘", dry_run=True)
    )

    # Then: 파일 쓰기 없이 planned 상태와 기준 보강 필요 정보를 반환해야 한다.
    assert result.status == "planned"
    assert result.workspace_root is None
    assert not (project / ".harnex").exists()
    assert result.verification_criteria[0].missing_threshold is True


def test_격리_작업공간에서_프로덕션_수정이_감지되면_원본에_반영하지_않는다(tmp_path):
    # Given: 원본 프로젝트에는 프로덕션 코드가 있고 fake agent는 격리 작업공간만 수정한다.
    project = _make_python_project(tmp_path)

    def fake_runner(prompt, *, agent=None, project_root=None):
        root = Path(project_root)
        (root / "src" / "app.py").write_text("def add(a, b):\n    return 0\n", encoding="utf-8")
        (root / "tests").mkdir(exist_ok=True)
        (root / "tests" / "test_app.py").write_text(
            "def test_예시():\n    assert True\n",
            encoding="utf-8",
        )
        return FakeAgentResult()

    # When: 검증을 실행한다.
    result = run_verification(
        VerifyRequest(
            project_root=project,
            prompt="덧셈 테스트해줘",
            output_dir=tmp_path / "out",
        ),
        agent_runner=fake_runner,
    )

    # Then: 원본 프로덕션 코드는 그대로이고 위반 내역이 실패 결과에 남아야 한다.
    assert result.status == "failed"
    assert result.production_write_violations[0].path == "src/app.py"
    assert (project / "src" / "app.py").read_text(encoding="utf-8") == (
        "def add(a, b):\n    return a + b\n"
    )
    assert not (project / "tests" / "test_app.py").exists()


def test_테스트가_통과하면_허용된_테스트_파일만_원본에_반영한다(tmp_path):
    # Given: 프로덕션 코드는 올바르고 fake agent는 격리 작업공간에 살아있는 명세 테스트만 작성한다.
    project = _make_python_project(tmp_path)

    def fake_runner(prompt, *, agent=None, project_root=None):
        root = Path(project_root)
        (root / "tests").mkdir(exist_ok=True)
        (root / "tests" / "test_app.py").write_text(
            "\n".join(
                [
                    "from src.app import add",
                    "",
                    "def test_두_숫자를_더하면_합계를_반환한다():",
                    "    # Given: 사용자가 1과 2를 더하려고 한다.",
                    "    left = 1",
                    "    right = 2",
                    "",
                    "    # When: 프로덕션 덧셈 함수를 호출한다.",
                    "    result = add(left, right)",
                    "",
                    "    # Then: 결과는 3이어야 하며 실패하면",
                    "    # 프로덕션 덧셈 명세를 만족하지 못한 것이다.",
                    "    assert result == 3",
                    "",
                ]
            ),
            encoding="utf-8",
        )
        return FakeAgentResult()

    # When: 검증을 실행한다.
    result = run_verification(
        VerifyRequest(
            project_root=project,
            prompt="1과 2를 더하면 3이 되는지 테스트해줘",
            output_dir=tmp_path / "out",
        ),
        agent_runner=fake_runner,
    )

    # Then: 테스트가 통과하고 원본에는 테스트 파일만 반영되어 살아있는 명세가 남아야 한다.
    assert result.status == "passed"
    assert result.failed_tests == []
    assert (project / "tests" / "test_app.py").exists()
    assert (project / "src" / "app.py").read_text(encoding="utf-8") == (
        "def add(a, b):\n    return a + b\n"
    )


def test_harnex_cli_호출_실패는_구조화된_agent_failed로_보고한다(tmp_path):
    # Given: harnex-cli 실행 경계에서 RuntimeError가 발생하는 상황이다.
    project = _make_python_project(tmp_path)

    def failing_runner(prompt, *, agent=None, project_root=None):
        raise RuntimeError("harnex-cli 모듈을 찾을 수 없습니다.")

    # When: 검증을 실행한다.
    result = run_verification(
        VerifyRequest(
            project_root=project,
            prompt="덧셈 테스트해줘",
            output_dir=tmp_path / "out",
        ),
        agent_runner=failing_runner,
    )

    # Then: 예외를 밖으로 던지지 않고 GUI가 읽을 수 있는 실패 finding으로 남겨야 한다.
    assert result.status == "failed"
    assert result.findings[-1].type == "agent_failed"
    assert "harnex-cli" in result.findings[-1].message


def _make_python_project(tmp_path) -> Path:
    project = tmp_path / "project"
    (project / "src").mkdir(parents=True)
    (project / "src" / "__init__.py").write_text("", encoding="utf-8")
    (project / "src" / "app.py").write_text("def add(a, b):\n    return a + b\n", encoding="utf-8")
    (project / "pyproject.toml").write_text("[project]\nname = 'sample'\n", encoding="utf-8")
    return project
