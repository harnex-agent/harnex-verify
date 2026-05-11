# harnex-verify

`harnex-verify`는 구현된 코드가 요구사항을 만족하는지 테스트 코드로 검증하는 Typer 기반 CLI입니다.

이 도구의 목표는 단순히 테스트 명령을 실행하는 것이 아닙니다. 요구사항별 통과 기준과 임계값을 명확히 만들고, 테스트 코드를 한글 테스트명과 Given/When/Then 주석으로 작성해 살아있는 프로덕션 명세로 남기는 것입니다.

## 핵심 원칙

- 원본 프로젝트의 프로덕션 코드는 절대로 수정하지 않습니다.
- 테스트 작성은 `harnex-cli`를 통해 Codex/Claude 에이전트에 위임합니다.
- 에이전트는 원본 프로젝트가 아니라 격리 검증 작업공간에서 실행됩니다.
- 격리 작업공간에서도 프로덕션 코드 변경이 감지되면 검증은 즉시 실패합니다.
- 테스트가 기준을 통과하지 못하면 기본적으로 프로덕션 코드가 명세를 만족하지 못한 것으로 판정합니다.
- 테스트명, 테스트 의도, Given/When/Then 주석은 한글로 자세히 작성합니다.

## 설치

Python 3.12 이상이 필요합니다.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -e '.[test]'
```

실제 테스트 코드 자동 작성을 실행하려면 `harnex-cli`도 Python에서 import 가능해야 합니다. monorepo에서 함께 개발 중이면 `harnex-cli` 저장소를 editable로 설치합니다.

```bash
python -m pip install -e /path/to/harnex-cli
```

`harnex-cli`가 호출하는 외부 에이전트도 준비되어 있어야 합니다.

- Codex CLI 설치 및 인증
- Claude CLI 설치 및 인증
- `harnex-cli agent current`로 기본 에이전트 확인

`--dry-run`만 사용할 때는 `harnex-cli`나 외부 에이전트가 없어도 됩니다.

## 빠른 시작

현재 프로젝트를 분석하고, 파일 쓰기 없이 검증 계획만 JSON으로 확인합니다.

```bash
harnex-verify run \
  --project-root . \
  --prompt "결제 금액 검증 로직 테스트해줘" \
  --dry-run \
  --json
```

실제 검증을 실행합니다.

```bash
harnex-verify run \
  --project-root /path/to/project \
  --prompt "결제 금액 검증 로직 테스트해줘" \
  --session-id payment-validation \
  --output-dir /path/to/project/.harnex/sessions/payment-validation \
  --agent codex \
  --write-agent-assets
```

실행 흐름은 다음과 같습니다.

```text
사용자 요청
  -> 요구사항과 테스트 기준 정리
  -> 기존 테스트 관례 분석
  -> 세션용 에이전트 지시문 생성
  -> 격리 검증 작업공간 생성
  -> harnex-cli로 테스트 코드 작성 요청
  -> 프로덕션 코드 변경 여부 검사
  -> 테스트 명령 실행
  -> verify.json / verify.md / 로그 생성
```

## 명령어

### run

검증 전체 흐름을 실행합니다.

```bash
harnex-verify run \
  --project-root /path/to/project \
  --prompt "이 부분 테스트해줘" \
  --requirements-file .harnex/sessions/session-1/clarify.json \
  --criteria-file .harnex/sessions/session-1/criteria.json \
  --session-id session-1 \
  --output-dir .harnex/sessions/session-1 \
  --agent codex \
  --json \
  --write-agent-assets
```

주요 옵션:

- `--project-root`: 검증 대상 프로젝트 루트입니다.
- `--prompt`: 사용자의 검증 요청입니다.
- `--target`: 검증 대상 파일, 디렉터리, 심볼 힌트입니다.
- `--requirements-file`: clarify 결과나 요구사항 Markdown/JSON 파일입니다.
- `--criteria-file`: 명시적인 테스트 기준 JSON/Markdown 파일입니다.
- `--session-id`: 세션 산출물 이름입니다.
- `--output-dir`: `verify.json`, `verify.md`, 로그, workspace가 저장될 위치입니다.
- `--agent`: `harnex-cli`가 사용할 에이전트입니다. 예: `codex`, `claude`.
- `--json`: 최종 결과를 JSON으로 stdout에 출력합니다.
- `--dry-run`: 파일 쓰기, 에이전트 실행, 테스트 실행 없이 계획만 만듭니다.
- `--write-agent-assets`: 세션용 `verify-skill.md`, `verify-rules.md`를 저장합니다.

종료 코드:

- `0`: 검증 통과 또는 dry-run 계획 생성 성공
- `1`: 검증 실패, 테스트 실패, 프로덕션 코드 수정 위반, 에이전트 실행 실패

### inspect

프로젝트 언어, 테스트 프레임워크, 추천 테스트 명령을 추론합니다.

```bash
harnex-verify inspect --project-root /path/to/project
```

예상 출력:

```json
{
  "project_root": "/path/to/project",
  "language": "python",
  "package_manager": "python",
  "test_framework": "pytest",
  "test_command": ["/path/to/python", "-m", "pytest"]
}
```

### prepare-agent

테스트 작성 에이전트가 따라야 할 세션 지시문을 생성합니다.

```bash
harnex-verify prepare-agent \
  --project-root /path/to/project \
  --prompt "결제 검증 테스트해줘" \
  --write-agent-assets
```

`--write-agent-assets`를 사용하면 output directory에 다음 파일이 저장됩니다.

- `verify-skill.md`
- `verify-rules.md`
- `rule-suggestions.md`

### plan-tests

요구사항에서 검증 기준만 뽑아 JSON으로 출력합니다.

```bash
harnex-verify plan-tests \
  --project-root /path/to/project \
  --prompt "1과 2를 더하면 3이 되는지 테스트해줘"
```

### run-tests

테스트 명령만 실행하고 stdout/stderr 로그 경로를 JSON으로 출력합니다.

```bash
harnex-verify run-tests --project-root /path/to/project
```

명령을 직접 지정할 수도 있습니다.

```bash
harnex-verify run-tests --project-root /path/to/project python -m pytest tests
```

### suggest-rules

이번 검증에서 장기 rule로 승격할 만한 테스트 작성 규칙 후보를 출력합니다.

```bash
harnex-verify suggest-rules \
  --project-root /path/to/project \
  --prompt "결제 검증 테스트해줘"
```

## 기준 파일 예시

`--criteria-file`은 JSON 또는 Markdown을 사용할 수 있습니다. JSON에서는 `verification_criteria` 또는 `criteria` 키를 읽습니다.

```json
{
  "verification_criteria": [
    {
      "id": "payment-minimum",
      "description": "결제 금액은 100원 이상이어야 한다.",
      "threshold": "amount >= 100",
      "expected": "100원 미만 결제 요청은 거부된다.",
      "failure_means": "프로덕션 결제 검증 코드가 최소 금액 명세를 만족하지 못한다."
    }
  ]
}
```

기준 파일이 없으면 요구사항 파일과 사용자 프롬프트에서 기준을 자동 도출합니다. 숫자나 경계값이 없는 기준은 `missing_threshold: true`로 표시해, 임의로 통과 처리하지 않습니다.

## 산출물

기본 output directory는 다음과 같습니다.

```text
<project-root>/.harnex/sessions/<session-id>/
```

주요 산출물:

- `verify.json`: GUI가 읽는 최종 구조화 결과
- `verify.md`: 사람이 읽는 검증 요약
- `verify-events.jsonl`: 진행 이벤트 스트림
- `workspace/`: 에이전트가 실행되는 격리 검증 작업공간
- `*.stdout.log`, `*.stderr.log`: 테스트 명령 실행 로그
- `verify-skill.md`, `verify-rules.md`: 선택적으로 저장되는 세션 지시문

## verify.json 구조

대표 필드는 다음과 같습니다.

```json
{
  "schema_version": "1",
  "session_id": "payment-validation",
  "status": "failed",
  "project_root": "/path/to/project",
  "workspace_root": "/path/to/project/.harnex/sessions/payment-validation/workspace",
  "requirements_summary": "결제 금액 검증 요구사항",
  "user_prompt": "결제 금액 검증 로직 테스트해줘",
  "target_summary": "결제 금액 검증 로직 테스트해줘",
  "verification_criteria": [],
  "test_changes": [],
  "test_runs": [],
  "failed_tests": [],
  "production_write_violations": [],
  "findings": [],
  "markdown_report": "## 검증 결과\n..."
}
```

`status` 값:

- `planned`: dry-run으로 계획만 생성됨
- `passed`: 테스트 작성, 변경 검사, 테스트 실행이 모두 통과됨
- `failed`: 기준 미달 테스트, 프로덕션 수정 위반, 테스트 명령 실패, 에이전트 실패

## 프로덕션 코드 보호 방식

`harnex-verify`는 다음 방식으로 원본 프로젝트를 보호합니다.

1. 원본 프로젝트를 output directory 아래 `workspace/`로 복사합니다.
2. `.git`, `.codex`, `.harnex`, `.venv`, `node_modules` 같은 디렉터리는 복사하지 않습니다.
3. `harnex-cli`는 원본이 아니라 `workspace/`를 `project_root`로 받습니다.
4. 에이전트 실행 전후 파일 스냅샷을 비교합니다.
5. 변경 파일이 테스트 산출물이 아니면 `production_write_violation`으로 실패합니다.
6. 테스트가 통과한 경우에만 허용된 테스트 파일 변경을 원본 프로젝트에 반영합니다.

허용되는 테스트 산출물 예:

- `tests/test_*.py`
- `test/*`
- `__tests__/*`
- `*.test.ts`
- `*.test.tsx`
- `*.spec.ts`
- `*.spec.tsx`
- 테스트 snapshot
- 테스트 fixture

## 테스트 코드 작성 규칙

생성되는 테스트는 프로덕션 코드의 살아있는 명세가 되어야 합니다.

예시:

```python
def test_결제_금액이_최소_기준보다_작으면_거부한다():
    # Given: 결제 최소 금액 기준은 100원이고, 사용자가 50원 결제를 요청한다.
    amount = 50

    # When: 프로덕션 결제 검증 로직으로 결제 가능 여부를 확인한다.
    result = validate_payment_amount(amount)

    # Then: 100원 미만 결제는 반드시 거부되어야 하며,
    # 실패하면 프로덕션 코드가 최소 금액 명세를 위반한 것이다.
    assert result.is_allowed is False
```

## 개발

테스트와 린트를 실행합니다.

```bash
source .venv/bin/activate
python -m pytest
python -m ruff check .
python -m ruff format --check .
```

현재 테스트 커버리지는 다음을 포함합니다.

- 기준 파일 파싱과 임계값 보존
- 임계값이 없는 기준의 `missing_threshold` 표시
- 격리 검증 작업공간 생성
- 프로덕션 코드 변경 위반 감지
- `harnex-cli` 호출 프롬프트 생성
- 테스트 통과 시 테스트 파일만 원본 반영
- dry-run JSON 출력
- Typer CLI 기본 명령

## 현재 MVP 경계

- Python, Node, Rust의 기본 테스트 명령만 추론합니다.
- 테스트 작성은 `harnex-cli`가 제공하는 Codex/Claude 실행 경계에 의존합니다.
- 실패 테스트의 expected/actual 추출은 현재 pytest 실패 요약 기반입니다.
- 프로덕션 코드 수정은 자동으로 고치지 않습니다. 검증 결과에 실패 테스트와 기준 미달 정보를 남깁니다.
