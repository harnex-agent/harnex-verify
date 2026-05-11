"""Typer entrypoint for harnex-verify."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

import typer

from harnex_verify.agent_assets import build_agent_assets
from harnex_verify.conventions import inspect_conventions
from harnex_verify.criteria import load_or_derive_criteria
from harnex_verify.models import VerifyRequest
from harnex_verify.paths import default_output_dir, resolve_project_root
from harnex_verify.project import inspect_project
from harnex_verify.prompt import normalize_prompt
from harnex_verify.requirements import load_requirements
from harnex_verify.test_runner import run_test_command
from harnex_verify.verifier import run_verification

app = typer.Typer(help="Write and run living-spec verification tests.")
ProjectRootOption = Annotated[
    Path,
    typer.Option("--project-root", exists=True, file_okay=False),
]
DEFAULT_PROJECT_ROOT = Path(".")


@app.command()
def run(
    project_root: ProjectRootOption = DEFAULT_PROJECT_ROOT,
    prompt: Annotated[str, typer.Option("--prompt")] = "이 부분 테스트해줘",
    target: Annotated[str | None, typer.Option("--target")] = None,
    requirements_file: Annotated[Path | None, typer.Option("--requirements-file")] = None,
    criteria_file: Annotated[Path | None, typer.Option("--criteria-file")] = None,
    session_id: Annotated[str, typer.Option("--session-id")] = "default",
    output_dir: Annotated[Path | None, typer.Option("--output-dir")] = None,
    agent: Annotated[str | None, typer.Option("--agent")] = None,
    json_output: Annotated[bool, typer.Option("--json")] = False,
    dry_run: Annotated[bool, typer.Option("--dry-run")] = False,
    write_agent_assets: Annotated[bool, typer.Option("--write-agent-assets")] = False,
) -> None:
    request = VerifyRequest(
        project_root=project_root,
        prompt=prompt,
        target=target,
        requirements_file=requirements_file,
        criteria_file=criteria_file,
        session_id=session_id,
        output_dir=output_dir,
        agent=agent,
        dry_run=dry_run,
        write_agent_assets=write_agent_assets,
    )
    result = run_verification(request)
    if json_output:
        _print_json(result.model_dump(mode="json"))
    else:
        typer.echo(result.markdown_report)
    if result.status == "failed":
        raise typer.Exit(1)


@app.command("inspect")
def inspect_cmd(
    project_root: ProjectRootOption = DEFAULT_PROJECT_ROOT,
) -> None:
    inspection = inspect_project(resolve_project_root(project_root))
    _print_json(inspection.model_dump(mode="json"))


@app.command("prepare-agent")
def prepare_agent(
    project_root: ProjectRootOption = DEFAULT_PROJECT_ROOT,
    prompt: Annotated[str, typer.Option("--prompt")] = "이 부분 테스트해줘",
    target: Annotated[str | None, typer.Option("--target")] = None,
    requirements_file: Annotated[Path | None, typer.Option("--requirements-file")] = None,
    criteria_file: Annotated[Path | None, typer.Option("--criteria-file")] = None,
    session_id: Annotated[str, typer.Option("--session-id")] = "default",
    output_dir: Annotated[Path | None, typer.Option("--output-dir")] = None,
    write_agent_assets: Annotated[bool, typer.Option("--write-agent-assets")] = False,
) -> None:
    root = resolve_project_root(project_root)
    resolved_output = output_dir or default_output_dir(root, session_id)
    intent = normalize_prompt(prompt, target)
    requirements = load_requirements(_resolve_cli_path(requirements_file, root))
    criteria = load_or_derive_criteria(
        _resolve_cli_path(criteria_file, root),
        requirements,
        intent.user_prompt,
    )
    assets = build_agent_assets(
        intent,
        criteria,
        inspect_conventions(root),
        output_dir=resolved_output,
        write_files=write_agent_assets,
    )
    _print_json(assets.model_dump(mode="json"))


@app.command("plan-tests")
def plan_tests(
    project_root: ProjectRootOption = DEFAULT_PROJECT_ROOT,
    prompt: Annotated[str, typer.Option("--prompt")] = "이 부분 테스트해줘",
    requirements_file: Annotated[Path | None, typer.Option("--requirements-file")] = None,
    criteria_file: Annotated[Path | None, typer.Option("--criteria-file")] = None,
) -> None:
    root = resolve_project_root(project_root)
    requirements = load_requirements(_resolve_cli_path(requirements_file, root))
    criteria = load_or_derive_criteria(_resolve_cli_path(criteria_file, root), requirements, prompt)
    _print_json({"verification_criteria": [item.model_dump(mode="json") for item in criteria]})


@app.command("run-tests")
def run_tests(
    project_root: ProjectRootOption = DEFAULT_PROJECT_ROOT,
    output_dir: Annotated[Path | None, typer.Option("--output-dir")] = None,
    command: Annotated[list[str] | None, typer.Argument()] = None,
) -> None:
    root = resolve_project_root(project_root)
    resolved_command = command or inspect_project(root).test_command
    resolved_output = output_dir or default_output_dir(root, "run-tests")
    result = run_test_command(resolved_command, cwd=root, output_dir=resolved_output)
    _print_json(result.model_dump(mode="json"))
    if result.exit_code != 0:
        raise typer.Exit(result.exit_code)


@app.command("suggest-rules")
def suggest_rules(
    project_root: ProjectRootOption = DEFAULT_PROJECT_ROOT,
    prompt: Annotated[str, typer.Option("--prompt")] = "이 부분 테스트해줘",
    requirements_file: Annotated[Path | None, typer.Option("--requirements-file")] = None,
    criteria_file: Annotated[Path | None, typer.Option("--criteria-file")] = None,
) -> None:
    root = resolve_project_root(project_root)
    intent = normalize_prompt(prompt)
    requirements = load_requirements(_resolve_cli_path(requirements_file, root))
    criteria = load_or_derive_criteria(_resolve_cli_path(criteria_file, root), requirements, prompt)
    assets = build_agent_assets(intent, criteria, inspect_conventions(root))
    typer.echo(assets.persistent_rule_suggestions)


def main() -> None:
    app()


def _resolve_cli_path(path: Path | None, root: Path) -> Path | None:
    if path is None:
        return None
    if path.is_absolute():
        return path
    return root / path


def _print_json(data: object) -> None:
    typer.echo(json.dumps(data, ensure_ascii=False, indent=2))
