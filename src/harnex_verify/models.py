"""Shared data models for harnex-verify."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

SCHEMA_VERSION = "1"


class HarnexModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class VerifyIntent(HarnexModel):
    user_prompt: str
    target: str | None = None
    target_summary: str


class LoadedRequirements(HarnexModel):
    summary: str
    text: str
    source_path: Path | None = None


class VerificationCriterion(HarnexModel):
    id: str
    description: str
    threshold: str | None = None
    expected: str | None = None
    failure_means: str
    source: str = "derived"
    missing_threshold: bool = False


class AgentAssets(HarnexModel):
    session_skill_path: Path | None = None
    session_rules_path: Path | None = None
    persistent_rule_suggestions_path: Path | None = None
    session_skill: str
    session_rules: str
    persistent_rule_suggestions: str


class TestChange(HarnexModel):
    __test__ = False

    path: str
    change_type: Literal["created", "modified", "deleted"]
    written_by: str = "harnex-cli"


class TestRunResult(HarnexModel):
    __test__ = False

    command: list[str]
    exit_code: int
    duration_ms: int
    stdout_path: Path
    stderr_path: Path


class FailedTest(HarnexModel):
    node_id: str
    criterion_id: str | None = None
    expected: str
    actual: str
    judgement: Literal[
        "production_code_does_not_satisfy_spec",
        "test_or_criteria_needs_review",
    ] = "production_code_does_not_satisfy_spec"


class ProductionWriteViolation(HarnexModel):
    path: str
    change_type: Literal["created", "modified", "deleted"]
    reason: str = "프로덕션 코드 수정은 허용되지 않는다."


class Finding(HarnexModel):
    type: str
    message: str
    path: str | None = None


class ProjectInspection(HarnexModel):
    project_root: Path
    language: str
    package_manager: str | None = None
    test_framework: str | None = None
    test_command: list[str]


class ConventionSummary(HarnexModel):
    sampled_files: list[str] = Field(default_factory=list)
    uses_korean_names: bool = False
    uses_given_when_then: bool = False
    notes: list[str] = Field(default_factory=list)


class AgentWriteResult(HarnexModel):
    exit_code: int
    stdout: str = ""
    stderr: str = ""
    prompt: str
    dry_run: bool = False


class VerifyRequest(HarnexModel):
    project_root: Path
    prompt: str
    target: str | None = None
    requirements_file: Path | None = None
    criteria_file: Path | None = None
    session_id: str = "default"
    output_dir: Path | None = None
    agent: str | None = None
    dry_run: bool = False
    write_agent_assets: bool = False


class VerifyResult(HarnexModel):
    schema_version: str = SCHEMA_VERSION
    session_id: str
    status: Literal["passed", "failed", "planned"]
    project_root: Path
    workspace_root: Path | None = None
    requirements_summary: str
    user_prompt: str
    target_summary: str
    verification_criteria: list[VerificationCriterion]
    agent_assets: AgentAssets
    test_changes: list[TestChange] = Field(default_factory=list)
    test_runs: list[TestRunResult] = Field(default_factory=list)
    failed_tests: list[FailedTest] = Field(default_factory=list)
    production_write_violations: list[ProductionWriteViolation] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    markdown_report: str


class VerifyEvent(HarnexModel):
    schema_version: str = SCHEMA_VERSION
    type: str
    step: str
    message: str
