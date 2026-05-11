"""Test command execution and log capture."""

from __future__ import annotations

import re
import subprocess
import time
from pathlib import Path

from harnex_verify.models import FailedTest, TestRunResult, VerificationCriterion


def run_test_command(
    command: list[str],
    *,
    cwd: Path,
    output_dir: Path,
    timeout_seconds: int = 300,
) -> TestRunResult:
    if not command:
        raise ValueError("No test command detected.")

    output_dir.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    completed = subprocess.run(
        command,
        cwd=cwd,
        text=True,
        capture_output=True,
        check=False,
        timeout=timeout_seconds,
    )
    duration_ms = int((time.monotonic() - started) * 1000)
    slug = _command_slug(command)
    stdout_path = output_dir / f"{slug}.stdout.log"
    stderr_path = output_dir / f"{slug}.stderr.log"
    stdout_path.write_text(completed.stdout or "", encoding="utf-8")
    stderr_path.write_text(completed.stderr or "", encoding="utf-8")
    return TestRunResult(
        command=command,
        exit_code=int(completed.returncode),
        duration_ms=duration_ms,
        stdout_path=stdout_path,
        stderr_path=stderr_path,
    )


def extract_failed_tests(
    test_run: TestRunResult,
    criteria: list[VerificationCriterion],
) -> list[FailedTest]:
    stdout = test_run.stdout_path.read_text(encoding="utf-8", errors="ignore")
    stderr = test_run.stderr_path.read_text(encoding="utf-8", errors="ignore")
    combined = stdout + "\n" + stderr
    node_ids = _pytest_failed_node_ids(combined)
    if not node_ids and test_run.exit_code != 0:
        node_ids = ["테스트 명령 실패"]

    criterion = criteria[0] if criteria else None
    return [
        FailedTest(
            node_id=node_id,
            criterion_id=criterion.id if criterion else None,
            expected=(
                criterion.expected
                if criterion and criterion.expected
                else "검증 기준을 만족해야 한다."
            ),
            actual="테스트 실행이 기준을 통과하지 못했다.",
        )
        for node_id in node_ids
    ]


def _pytest_failed_node_ids(text: str) -> list[str]:
    node_ids: list[str] = []
    for line in text.splitlines():
        if line.startswith("FAILED "):
            item = line.removeprefix("FAILED ").split(" - ", maxsplit=1)[0].strip()
            if item:
                node_ids.append(item)
    return node_ids


def _command_slug(command: list[str]) -> str:
    text = "-".join(command)
    return re.sub(r"[^a-zA-Z0-9_.-]+", "-", text).strip("-") or "test"
