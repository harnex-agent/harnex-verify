from __future__ import annotations

import json

from typer.testing import CliRunner

from harnex_verify.cli import app


def test_inspect_명령은_프로젝트_테스트_명령을_json으로_출력한다(tmp_path):
    # Given: pytest 기반으로 추론 가능한 Python 프로젝트가 있다.
    project = tmp_path / "project"
    project.mkdir()
    (project / "pyproject.toml").write_text("[project]\nname = 'sample'\n", encoding="utf-8")

    # When: inspect 명령을 실행한다.
    result = CliRunner().invoke(app, ["inspect", "--project-root", str(project)])

    # Then: GUI가 파싱할 수 있는 JSON에 pytest 실행 명령이 포함되어야 한다.
    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload["language"] == "python"
    assert payload["test_framework"] == "pytest"


def test_run_명령의_dry_run_json은_계획_상태를_출력한다(tmp_path):
    # Given: harnex-verify가 분석할 수 있는 빈 Python 프로젝트가 있다.
    project = tmp_path / "project"
    project.mkdir()
    (project / "pyproject.toml").write_text("[project]\nname = 'sample'\n", encoding="utf-8")

    # When: 실제 파일 쓰기를 하지 않는 dry-run JSON 실행을 요청한다.
    result = CliRunner().invoke(
        app,
        [
            "run",
            "--project-root",
            str(project),
            "--prompt",
            "이 부분 테스트해줘",
            "--dry-run",
            "--json",
        ],
    )

    # Then: 명령은 성공하고 결과는 planned 상태로 구조화되어야 한다.
    assert result.exit_code == 0
    payload = json.loads(result.stdout)
    assert payload["status"] == "planned"
    assert payload["verification_criteria"][0]["missing_threshold"] is True
