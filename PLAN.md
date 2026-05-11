# harnex-verify Typer 프로그램 구현 계획

## 출처

이 계획은 바로 상위 디렉토리의 `README.md`를 기준으로 작성한다. `harnex-verify`는 harnex 전체 흐름에서 구현된 코드와 요구사항 사이의 검증 공백을 줄이는 CLI이며, GUI가 subprocess로 호출할 수 있는 독립 Typer 프로그램으로 만든다.

## 목표

- 사용자가 "이 부분 테스트해줘"처럼 아주 짧게 요청해도 일관된 테스트 코드 작성과 검증 결과가 나오게 한다.
- 프로덕션 코드는 절대로 수정하지 않고, 테스트 코드와 검증 산출물만 작성한다.
- 프로젝트별 테스트 관례, Given/When/Then 주석 컨벤션, 실행 명령, 금지 패턴을 에이전트가 재사용할 수 있는 skill/rule 형태로 정리한다.
- 검증 작업마다 세션 전용 에이전트 지시문을 생성해 Claude/Codex 계열 코딩 에이전트가 같은 방식으로 테스트를 작성하게 한다.
- 구현 코드가 명확해진 요구사항을 충족하는지 검증한다.
- 필요한 테스트 코드를 작성하거나 작성할 테스트 계획을 산출한다.
- 테스트별 통과 기준과 임계값을 명확히 기록하고, 그 기준을 통과하지 못하면 프로덕션 코드가 요구사항을 만족하지 못한 것으로 판정한다.
- 프로젝트의 테스트 명령을 실행하고 결과를 구조화한다.
- 실패 시 실패한 테스트, 기대 기준, 실제 결과, 관련 프로덕션 코드 후보, 다음 조치 후보를 보고한다.
- GUI가 자유 형식 stdout을 파싱하지 않도록 JSON/JSONL 데이터 계약을 제공한다.
- Typer 함수는 얇게 유지하고 실제 검증 로직은 내부 Python 모듈로 분리한다.

## 비목표

- `harnex-verify`가 제품 코드를 직접 구현하는 코딩 에이전트 역할을 맡지 않는다.
- `harnex-verify`는 프로덕션 코드 수정을 제안하거나 수행하지 않는다. 검증 실패는 테스트 수정 요청이 아니라 프로덕션 코드가 명세를 만족하지 못했다는 신호로 보고한다.
- GUI, memory 반영, clarify 인터뷰 로직은 이 패키지의 책임이 아니다.
- 초기 버전에서 Tauri sidecar 번들링이나 PyInstaller 실행 파일 생성을 다루지 않는다.
- 장기 보존용 skill/rule을 사용자 승인 없이 프로젝트에 영구 반영하지 않는다. `harnex-verify`는 우선 세션 전용 지시문을 만들고, 영구 반영은 diff/preview를 거치거나 `harnex-memory`와 연동한다.

## 검증 불변조건

`harnex-verify`는 다음 불변조건을 깨면 안 된다.

- 프로덕션 코드 파일은 읽기 전용이다. 쓰기 허용 범위는 테스트 파일, 테스트 fixture, snapshot, 검증 세션 산출물로 제한한다.
- `harnex-cli`는 원본 프로젝트 루트가 아니라 격리된 검증 작업공간에서 실행한다. 원본 프로젝트에는 검증을 통과한 테스트 파일 변경만 반영할 수 있다.
- 테스트 코드 작성은 `harnex-cli` 모듈의 Python API 또는 Typer 서브앱을 통해 선택된 Codex/Claude 에이전트에 위임한다.
- `harnex-cli`에 전달하는 프롬프트에는 프로덕션 코드 수정 금지, 테스트 코드만 작성, Given/When/Then 한글 주석, 한글 테스트명, 테스트 기준 명시를 항상 포함한다.
- 에이전트 실행 전후로 변경 파일을 검사해 격리 작업공간 안에서도 허용 범위 밖 파일이 바뀌면 원본 반영 없이 검증을 즉시 실패 처리하고 `production_write_violation`으로 보고한다.
- 테스트 실패는 기본적으로 프로덕션 코드의 요구사항 미충족으로 해석한다. 테스트 자체가 잘못되었다고 판단하려면 기준 문서, 요구사항, 테스트명, Given/When/Then 설명 사이의 모순이 명확해야 한다.
- 통과 기준이 모호한 요구사항은 임의로 통과 처리하지 않는다. `verification_criteria`에 기준 누락 상태를 남기고 GUI가 사용자에게 기준 보강을 요구할 수 있게 한다.

## 핵심 제품 방향

`harnex-verify`의 핵심 가치는 테스트 실행 자체보다 "테스트를 잘 쓰게 만드는 반복 가능한 맥락"에 있다.

사용자가 다음처럼 입력해도:

```text
이 부분 테스트해줘
```

CLI는 프로젝트와 변경 내용을 분석해 다음 산출물을 만든다.

- 테스트 대상 추정: 최근 변경 파일, 명시된 파일, diff, 요구사항 산출물을 바탕으로 검증 범위를 좁힌다.
- 검증 기준 정리: 요구사항별 기대 동작, 임계값, 허용 오차, 실패 판정 조건을 명확한 테스트 기준으로 만든다.
- 테스트 작성 규칙: 한글 테스트 의도, Given/When/Then 한글 주석, 상세한 맥락 주석, 프로젝트별 fixture/mock 관례를 정리한다.
- 에이전트 지시문: Claude/Codex가 테스트 코드를 작성할 때 따라야 할 session skill/rule 프롬프트를 만든다.
- 실행 계획: 어떤 테스트 파일을 추가/수정하고 어떤 명령으로 검증할지 구조화한다.
- 테스트 코드 작성: `harnex-cli` 모듈을 통해 선택된 코딩 에이전트에 테스트 작성만 위임한다.
- 검증 결과: 테스트 작성 내역, 실행 로그, 실패한 테스트 목록, 기준 대비 실제 결과, 다음 조치를 JSON과 Markdown으로 남긴다.

즉, 흐름은 다음과 같다.

```text
짧은 사용자 요청
  -> 프로젝트/변경사항/테스트 관례 분석
  -> 요구사항별 테스트 기준/임계값 정리
  -> 세션용 verify skill/rule 생성
  -> 격리 검증 작업공간 생성
  -> harnex-cli 모듈로 코딩 에이전트에 테스트 작성만 지시
  -> 프로덕션 코드 변경 금지 검증
  -> 테스트 실행
  -> 기준 미달 테스트를 프로덕션 코드 결함 후보로 분류
  -> 실패 테스트 목록과 기준 대비 실제 결과 보고
  -> 재사용 가능한 rule 후보 제안
```

## 예상 패키지 구조

```text
harnex-verify/
  pyproject.toml
  README.md
  PLAN.md
  src/
    harnex_verify/
      __init__.py
      cli.py
      models.py
      paths.py
      events.py
      project.py
      prompt.py
      requirements.py
      criteria.py
      workspace.py
      conventions.py
      agent_assets.py
      production_guard.py
      test_writer.py
      test_runner.py
      verifier.py
      report.py
  tests/
    test_cli.py
    test_paths.py
    test_models.py
    test_criteria.py
    test_workspace.py
    test_production_guard.py
    test_test_writer.py
    test_verifier.py
```

## CLI 설계

엔트리포인트는 `harnex-verify`로 둔다.

```bash
harnex-verify run \
  --project-root /path/to/project \
  --prompt "이 부분 테스트해줘" \
  --requirements-file .harnex/sessions/<session-id>/clarify.json \
  --session-id <session-id> \
  --output-dir .harnex/sessions/<session-id>
```

주요 명령:

- `run`: 요구사항 로드, 테스트 작성/검토, 테스트 실행, 최종 검증 보고서 생성까지 수행한다.
- `prepare-agent`: 짧은 사용자 요청과 프로젝트 관례를 바탕으로 세션용 skill/rule 지시문을 생성한다.
- `plan-tests`: 요구사항과 프로젝트 구조를 바탕으로 어떤 테스트가 필요한지 계획만 출력한다.
- `run-tests`: 테스트 명령만 실행하고 결과를 구조화한다.
- `inspect`: 프로젝트의 테스트 프레임워크와 추천 테스트 명령을 추론한다.
- `suggest-rules`: 이번 검증에서 발견한 반복 가능한 테스트 작성 규칙을 영구 rule 후보로 제안한다.

공통 옵션:

- `--project-root`: 검증 대상 프로젝트 루트.
- `--prompt`: 사용자의 짧은 검증 요청.
- `--target`: 사용자가 명시한 파일, 디렉토리, 심볼, 테스트 대상 힌트.
- `--requirements-file`: clarify 결과 또는 요구사항 JSON/Markdown 파일.
- `--criteria-file`: 요구사항별 기대 동작, 임계값, 허용 오차를 담은 검증 기준 파일.
- `--session-id`: 세션 산출물 디렉토리 이름.
- `--output-dir`: `verify.json`, `verify-events.jsonl` 등을 저장할 위치.
- `--agent`: 테스트 코드를 작성할 때 `harnex-cli`가 사용할 에이전트. 생략하면 `harnex-cli`의 기본 에이전트를 따른다.
- `--json`: 최종 결과를 stdout에 JSON으로 출력한다.
- `--event-stream`: 진행 이벤트를 JSON Lines로 stdout에 출력한다.
- `--dry-run`: 파일 쓰기와 테스트 실행 없이 계획만 만든다.
- `--write-agent-assets`: 생성된 세션용 skill/rule 파일을 output directory에 저장한다.

## 데이터 계약

진행 이벤트는 JSON Lines로 기록한다.

```json
{"schema_version":"1","type":"step_started","step":"inspect_project","message":"프로젝트 구조를 분석합니다."}
{"schema_version":"1","type":"test_run_finished","command":"pytest","exit_code":0,"duration_ms":1234}
```

최종 결과는 `verify.json`에 저장한다.

```json
{
  "schema_version": "1",
  "session_id": "example-session",
  "status": "failed",
  "project_root": "/path/to/project",
  "workspace_root": "/tmp/harnex-verify/example-session/workspace",
  "requirements_summary": "사용자 요구사항 요약",
  "user_prompt": "이 부분 테스트해줘",
  "target_summary": "최근 변경된 결제 검증 로직",
  "verification_criteria": [
    {
      "id": "payment-amount-boundary",
      "description": "결제 금액은 최소 100원 이상이어야 한다.",
      "threshold": "amount >= 100",
      "failure_means": "프로덕션 결제 검증 로직이 최소 금액 요구사항을 만족하지 못한다."
    }
  ],
  "agent_assets": {
    "session_skill_path": "verify-skill.md",
    "session_rules_path": "verify-rules.md",
    "persistent_rule_suggestions_path": "rule-suggestions.md"
  },
  "test_changes": [
    {
      "path": "tests/test_payment_validation.py",
      "change_type": "created",
      "written_by": "harnex-cli"
    }
  ],
  "test_runs": [
    {
      "command": "pytest",
      "exit_code": 1,
      "stdout_path": "pytest.stdout.log",
      "stderr_path": "pytest.stderr.log"
    }
  ],
  "failed_tests": [
    {
      "node_id": "tests/test_payment_validation.py::test_결제_금액이_최소_기준보다_작으면_거부한다",
      "criterion_id": "payment-amount-boundary",
      "expected": "100원 미만 결제 요청은 거부된다.",
      "actual": "50원 결제 요청이 승인되었다.",
      "judgement": "production_code_does_not_satisfy_spec"
    }
  ],
  "production_write_violations": [],
  "findings": [
    {
      "type": "failed_threshold",
      "message": "최소 결제 금액 기준을 통과하지 못했다."
    }
  ],
  "markdown_report": "## 검증 결과\n..."
}
```

## 핵심 모듈 책임

- `cli.py`: Typer 명령과 옵션 파싱, exit code 변환, stdout 출력만 담당한다.
- `models.py`: Pydantic 모델로 입력, 이벤트, 테스트 결과, 최종 보고서 스키마를 정의한다.
- `paths.py`: 프로젝트 루트 하위 경로 검증, symlink 해석, 안전한 파일 접근을 담당한다.
- `project.py`: 언어, 패키지 매니저, 테스트 프레임워크, 기본 테스트 명령을 탐지한다.
- `prompt.py`: 짧은 사용자 요청을 검증 의도, 대상 힌트, 필요한 보강 질문 후보로 정규화한다.
- `conventions.py`: 기존 테스트 파일을 분석해 테스트명, fixture, mock, 디렉토리 구조, 주석 스타일을 추출한다.
- `agent_assets.py`: 세션용 skill/rule 지시문과 영구 rule 후보 문서를 생성한다.
- `requirements.py`: clarify 결과 JSON 또는 Markdown 요구사항을 내부 모델로 변환한다.
- `criteria.py`: 요구사항을 테스트 가능한 기준, 임계값, 허용 오차, 실패 의미로 정규화한다.
- `workspace.py`: 원본 프로젝트를 기준으로 격리된 검증 작업공간을 만들고, 허용된 테스트 변경만 원본에 반영할 수 있게 준비한다.
- `production_guard.py`: 에이전트 실행 전후 변경 파일을 검사해 프로덕션 코드 변경을 차단하고 위반 내역을 기록한다.
- `test_writer.py`: 요구사항 기반 테스트 계획을 만들고, `harnex-cli` 모듈을 통해 선택된 코딩 에이전트에 테스트 코드 작성만 위임한다.
- `test_runner.py`: 허용된 테스트 명령을 subprocess로 실행하고 로그를 저장한다.
- `verifier.py`: 전체 검증 흐름을 오케스트레이션한다.
- `report.py`: GUI와 사람이 읽을 수 있는 Markdown 보고서를 만든다.

## 테스트 작성 컨벤션

상위 README의 방향을 따른다.

- 테스트 이름과 설명은 한글로 작성하고, 요구사항과 실패 시 의미가 드러나야 한다.
- Given/When/Then 단계에는 한글 주석을 남긴다.
- Given 주석은 전제, fixture, 입력 데이터, 임계값을 설명한다.
- When 주석은 사용자가 수행하는 행동이나 프로덕션 함수 호출을 설명한다.
- Then 주석은 기대 결과, 통과 기준, 실패 시 프로덕션 코드 결함으로 판단하는 이유를 설명한다.
- 숫자, 점수, 시간, 개수, 확률, 경계값이 있는 요구사항은 테스트 안에 명시적인 임계값을 둔다.
- 실패한 테스트는 보고서의 `failed_tests`에 정리하며, 테스트명, 기준, 기대값, 실제값, 관련 요구사항을 함께 남긴다.
- 테스트 코드는 단순 실행 수단이 아니라 비즈니스 로직의 살아있는 스펙 문서가 되도록 한다.

예상 테스트 형태:

```python
def test_결제_금액이_최소_기준보다_작으면_거부한다():
    # Given: 결제 최소 금액 기준은 100원이고, 사용자가 50원 결제를 요청한다.
    amount = 50

    # When: 프로덕션 결제 검증 로직으로 결제 가능 여부를 확인한다.
    result = validate_payment_amount(amount)

    # Then: 100원 미만 결제는 반드시 거부되어야 하며, 통과하면 프로덕션 코드가 최소 금액 명세를 위반한 것이다.
    assert result.is_allowed is False
```

## harnex-cli 연동 설계

테스트 코드 작성은 `harnex-verify`가 직접 에이전트 프로세스를 구성하지 않고 `harnex-cli` 모듈을 사용한다.

- `harnex_verify.test_writer`는 `harnex_cli.api.run_agent`를 호출해 테스트 작성 프롬프트를 전달한다.
- `--agent`가 지정되면 `harnex-cli`의 agent override로 전달하고, 지정되지 않으면 `harnex-cli` 기본 에이전트를 사용한다.
- `run_agent`의 `project_root`에는 원본 프로젝트가 아니라 `workspace.py`가 만든 격리 검증 작업공간을 전달한다.
- 프롬프트에는 허용 파일 범위, 금지 파일 범위, 테스트 기준, 한글 테스트명, Given/When/Then 한글 주석 요구사항을 포함한다.
- 에이전트 실행 전 `production_guard.py`가 기준 상태를 기록하고, 실행 후 변경 파일이 테스트/fixture/snapshot/검증 산출물에만 속하는지 검사한다.
- 프로덕션 파일 변경이 격리 작업공간에서 감지되면 원본 프로젝트에는 어떤 변경도 반영하지 않고 `status`를 `failed`로 만들며 테스트 실행을 중단한다.
- 이 경우 보고서에는 테스트 실패가 아니라 `production_write_violation`으로 기록한다.

## 구현 단계

1. `pyproject.toml`을 만들고 `typer`, `pydantic`, `pytest`, `ruff`, `harnex-cli` 기반 Python 패키지 골격을 구성한다.
2. Typer 엔트리포인트와 `run`, `inspect`, `prepare-agent`, `plan-tests`, `run-tests`, `suggest-rules` 명령을 빈 동작으로 먼저 연결한다.
3. `models.py`에 입력/출력 JSON 스키마와 이벤트 모델을 정의한다.
4. `paths.py`에 프로젝트 루트 밖 접근을 막는 경로 검증 유틸리티를 구현한다.
5. `prompt.py`에서 짧은 사용자 요청을 내부 `VerifyIntent`로 정규화한다.
6. `criteria.py`에서 요구사항을 테스트 가능한 기준, 임계값, 허용 오차, 실패 의미로 변환한다.
7. `project.py`에서 Python, Node, Rust 등 최소한의 테스트 명령 탐지를 구현한다.
8. `conventions.py`에서 기존 테스트 파일을 샘플링해 프로젝트 테스트 관례를 추출한다.
9. `agent_assets.py`에서 세션용 verify skill/rule Markdown을 생성한다.
10. `requirements.py`에서 clarify JSON과 Markdown 요구사항을 읽는 로더를 구현한다.
11. `workspace.py`에서 원본 프로젝트를 격리 검증 작업공간으로 복제하거나 연결하고, 허용된 테스트 변경만 원본에 반영할 수 있게 한다.
12. `production_guard.py`에서 테스트 코드 작성 전후 변경 파일을 검사해 프로덕션 코드 수정 금지를 강제한다.
13. `test_writer.py`에서 `harnex-cli` 모듈을 호출해 테스트 파일 생성을 위임한다.
14. `test_runner.py`에서 subprocess 실행, timeout, stdout/stderr 로그 저장, exit code 수집을 구현한다.
15. `verifier.py`가 전체 흐름을 묶어 `verify.json`, `verify-events.jsonl`, 에이전트 지시문, 로그 파일을 생성하게 한다.
16. CLI 단위 테스트와 핵심 로직 테스트를 작성하고 `uv run pytest`, `uv run ruff check`로 검증한다.

## MVP 범위

첫 버전은 안전하고 재현 가능한 검증 실행에 집중한다.

- 짧은 사용자 프롬프트 수집 및 정규화
- 요구사항 파일 로드
- 프로젝트 루트 안전성 검증
- 테스트 프레임워크 탐지
- 기존 테스트 관례 요약
- 요구사항별 테스트 기준과 임계값 정리
- 세션용 skill/rule 지시문 생성
- 격리 검증 작업공간 생성
- `harnex-cli` 모듈을 통한 테스트 코드 작성
- 프로덕션 코드 변경 금지 검사
- 테스트 실행
- JSONL 이벤트 기록
- `verify.json` 최종 결과 생성
- Markdown 검증 요약 생성

테스트 코드 자동 작성은 MVP에 포함한다. 단, 작성 범위는 테스트 파일과 테스트 보조 산출물로 제한하며, 프로덕션 코드 변경이 감지되면 즉시 실패 처리한다.

## 검증 전략

- `pytest`로 모델 직렬화, 경로 보안, CLI exit code, 테스트 명령 실행 결과를 검증한다.
- 임시 프로젝트 fixture를 만들어 성공/실패 테스트 실행을 모두 확인한다.
- 프로젝트 루트 밖 파일 접근, symlink 탈출, 존재하지 않는 요구사항 파일 같은 실패 케이스를 테스트한다.
- 테스트 기준이 있는 요구사항은 기준/임계값이 `verification_criteria`에 남는지 검증한다.
- 기준을 통과하지 못한 테스트가 `failed_tests`에 기대값, 실제값, 판정 이유와 함께 정리되는지 검증한다.
- `harnex-cli` 실행이 원본 프로젝트가 아니라 격리 검증 작업공간을 대상으로 호출되는지 검증한다.
- `harnex-cli`를 mock 처리해 테스트 코드 작성 요청 프롬프트에 프로덕션 코드 수정 금지, 한글 테스트명, Given/When/Then 주석, 기준 명시가 포함되는지 검증한다.
- 에이전트 실행 후 격리 작업공간에서 프로덕션 코드 변경이 감지되면 원본 반영 없이 테스트 실행을 중단하고 `production_write_violation`으로 실패하는지 검증한다.
- "이 부분 테스트해줘" 같은 짧은 프롬프트가 안정적인 `VerifyIntent`, 세션 skill/rule, 테스트 계획으로 변환되는지 스냅샷 테스트로 검증한다.
- `ruff check`와 `ruff format --check`를 CI 후보 명령으로 둔다.

## 향후 확장

- 실패 원인 분류와 수정 제안 품질 개선
- 테스트 히스토리와 실패 원인 추적
- `harnex-cli` 에이전트 실행 옵션, 격리 작업공간 전략, 테스트 변경 반영 정책 고도화
- GUI에서 테스트 변경 diff를 승인한 뒤 적용하는 흐름
- 검증 후 반복 가능한 테스트 작성 규칙을 `harnex-memory`로 전달해 프로젝트 rule/skill로 승격
- Python 외 언어별 테스트 프레임워크 탐지 고도화
- SQLite 세션 저장소와 연동
