"""Verification orchestration."""

from __future__ import annotations

import json
from pathlib import Path

from harnex_verify.agent_assets import build_agent_assets
from harnex_verify.conventions import inspect_conventions
from harnex_verify.criteria import load_or_derive_criteria
from harnex_verify.events import EventRecorder
from harnex_verify.models import (
    AgentAssets,
    FailedTest,
    Finding,
    ProductionWriteViolation,
    TestChange,
    TestRunResult,
    VerificationCriterion,
    VerifyRequest,
    VerifyResult,
)
from harnex_verify.paths import default_output_dir, resolve_project_root
from harnex_verify.production_guard import (
    allowed_test_changes,
    diff_snapshots,
    production_write_violations,
    snapshot_files,
)
from harnex_verify.project import inspect_project
from harnex_verify.prompt import normalize_prompt
from harnex_verify.report import render_markdown_report
from harnex_verify.requirements import load_requirements
from harnex_verify.test_runner import extract_failed_tests, run_test_command
from harnex_verify.test_writer import AgentRunner, write_tests_with_agent
from harnex_verify.workspace import apply_allowed_test_changes, create_isolated_workspace


def run_verification(
    request: VerifyRequest,
    *,
    agent_runner: AgentRunner | None = None,
) -> VerifyResult:
    project_root = resolve_project_root(request.project_root)
    output_dir = (
        request.output_dir or default_output_dir(project_root, request.session_id)
    ).resolve()
    event_path = None if request.dry_run else output_dir / "verify-events.jsonl"
    recorder = EventRecorder(event_path)

    recorder.record("step_started", "normalize_prompt", "사용자 요청을 검증 의도로 정규화합니다.")
    intent = normalize_prompt(request.prompt, request.target)
    requirements = load_requirements(
        _resolve_optional_path(request.requirements_file, project_root)
    )

    recorder.record("step_started", "criteria", "요구사항별 테스트 기준을 정리합니다.")
    criteria = load_or_derive_criteria(
        _resolve_optional_path(request.criteria_file, project_root),
        requirements,
        intent.user_prompt,
    )

    recorder.record("step_started", "inspect_project", "프로젝트 구조와 테스트 명령을 분석합니다.")
    inspection = inspect_project(project_root)
    conventions = inspect_conventions(project_root)
    findings = _criteria_findings(criteria)

    assets = build_agent_assets(
        intent,
        criteria,
        conventions,
        output_dir=output_dir,
        write_files=request.write_agent_assets and not request.dry_run,
    )

    if request.dry_run:
        return _finalize_result(
            session_id=request.session_id,
            status="planned",
            project_root=project_root,
            workspace_root=None,
            requirements_summary=requirements.summary,
            user_prompt=intent.user_prompt,
            target_summary=intent.target_summary,
            criteria=criteria,
            assets=assets,
            findings=[
                *findings,
                Finding(
                    type="planned",
                    message="드라이런이라 파일 쓰기와 테스트 실행을 건너뛰었다.",
                ),
            ],
        )

    output_dir.mkdir(parents=True, exist_ok=True)
    recorder.record("step_started", "workspace", "격리 검증 작업공간을 생성합니다.")
    workspace = create_isolated_workspace(project_root, output_dir)

    before = snapshot_files(workspace.workspace_root)
    recorder.record(
        "step_started",
        "write_tests",
        "harnex-cli를 통해 테스트 코드 작성을 요청합니다.",
    )
    try:
        write_result = write_tests_with_agent(
            workspace.workspace_root,
            intent,
            criteria,
            conventions,
            agent=request.agent,
            runner=agent_runner,
        )
    except RuntimeError as exc:
        result = _finalize_result(
            session_id=request.session_id,
            status="failed",
            project_root=project_root,
            workspace_root=workspace.workspace_root,
            requirements_summary=requirements.summary,
            user_prompt=intent.user_prompt,
            target_summary=intent.target_summary,
            criteria=criteria,
            assets=assets,
            findings=[
                *findings,
                Finding(type="agent_failed", message=str(exc)),
            ],
        )
        _write_result(output_dir, result)
        return result
    after = snapshot_files(workspace.workspace_root)
    all_changes = diff_snapshots(before, after)
    test_changes = allowed_test_changes(all_changes)
    violations = production_write_violations(all_changes)

    if violations:
        result = _finalize_result(
            session_id=request.session_id,
            status="failed",
            project_root=project_root,
            workspace_root=workspace.workspace_root,
            requirements_summary=requirements.summary,
            user_prompt=intent.user_prompt,
            target_summary=intent.target_summary,
            criteria=criteria,
            assets=assets,
            test_changes=test_changes,
            violations=violations,
            findings=[
                *findings,
                Finding(
                    type="production_write_violation",
                    message=(
                        "에이전트가 격리 작업공간에서 프로덕션 코드를 수정해 "
                        "테스트 실행을 중단했다."
                    ),
                ),
            ],
        )
        _write_result(output_dir, result)
        return result

    if write_result.exit_code != 0:
        result = _finalize_result(
            session_id=request.session_id,
            status="failed",
            project_root=project_root,
            workspace_root=workspace.workspace_root,
            requirements_summary=requirements.summary,
            user_prompt=intent.user_prompt,
            target_summary=intent.target_summary,
            criteria=criteria,
            assets=assets,
            test_changes=test_changes,
            findings=[
                *findings,
                Finding(
                    type="agent_failed",
                    message=write_result.stderr or "harnex-cli 에이전트 실행이 실패했다.",
                ),
            ],
        )
        _write_result(output_dir, result)
        return result

    if not inspection.test_command:
        result = _finalize_result(
            session_id=request.session_id,
            status="failed",
            project_root=project_root,
            workspace_root=workspace.workspace_root,
            requirements_summary=requirements.summary,
            user_prompt=intent.user_prompt,
            target_summary=intent.target_summary,
            criteria=criteria,
            assets=assets,
            test_changes=test_changes,
            findings=[
                *findings,
                Finding(type="no_test_command", message="실행할 테스트 명령을 찾지 못했다."),
            ],
        )
        _write_result(output_dir, result)
        return result

    recorder.record("step_started", "run_tests", "격리 작업공간에서 테스트 명령을 실행합니다.")
    test_run = run_test_command(
        inspection.test_command,
        cwd=workspace.workspace_root,
        output_dir=output_dir,
    )
    failed_tests = extract_failed_tests(test_run, criteria) if test_run.exit_code != 0 else []
    status = "failed" if failed_tests else "passed"
    if status == "passed":
        apply_allowed_test_changes(workspace, test_changes)

    result = _finalize_result(
        session_id=request.session_id,
        status=status,
        project_root=project_root,
        workspace_root=workspace.workspace_root,
        requirements_summary=requirements.summary,
        user_prompt=intent.user_prompt,
        target_summary=intent.target_summary,
        criteria=criteria,
        assets=assets,
        test_changes=test_changes,
        test_runs=[test_run],
        failed_tests=failed_tests,
        findings=[
            *findings,
            *(
                [
                    Finding(
                        type="failed_threshold",
                        message="하나 이상의 테스트가 명시된 기준을 통과하지 못했다.",
                    )
                ]
                if failed_tests
                else []
            ),
        ],
    )
    _write_result(output_dir, result)
    return result


def _finalize_result(
    *,
    session_id: str,
    status: str,
    project_root: Path,
    workspace_root: Path | None,
    requirements_summary: str,
    user_prompt: str,
    target_summary: str,
    criteria: list[VerificationCriterion],
    assets: AgentAssets,
    test_changes: list[TestChange] | None = None,
    test_runs: list[TestRunResult] | None = None,
    failed_tests: list[FailedTest] | None = None,
    violations: list[ProductionWriteViolation] | None = None,
    findings: list[Finding] | None = None,
) -> VerifyResult:
    result = VerifyResult(
        session_id=session_id,
        status=status,  # type: ignore[arg-type]
        project_root=project_root,
        workspace_root=workspace_root,
        requirements_summary=requirements_summary,
        user_prompt=user_prompt,
        target_summary=target_summary,
        verification_criteria=criteria,
        agent_assets=assets,
        test_changes=test_changes or [],
        test_runs=test_runs or [],
        failed_tests=failed_tests or [],
        production_write_violations=violations or [],
        findings=findings or [],
        markdown_report="",
    )
    return result.model_copy(update={"markdown_report": render_markdown_report(result)})


def _criteria_findings(criteria: list[VerificationCriterion]) -> list[Finding]:
    return [
        Finding(
            type="missing_threshold",
            message=f"{criterion.id} 기준에 명시적 임계값이 없다.",
        )
        for criterion in criteria
        if criterion.missing_threshold
    ]


def _write_result(output_dir: Path, result: VerifyResult) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "verify.json").write_text(
        json.dumps(result.model_dump(mode="json"), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (output_dir / "verify.md").write_text(result.markdown_report, encoding="utf-8")


def _resolve_optional_path(path: Path | None, project_root: Path) -> Path | None:
    if path is None:
        return None
    candidate = Path(path).expanduser()
    if candidate.is_absolute():
        return candidate.resolve()
    return (project_root / candidate).resolve()
