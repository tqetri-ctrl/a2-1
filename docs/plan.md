# 용돈 기입장(budget_app) 구현 계획

- 기준 문서: [mission.md](mission.md)
- 상태: **확정** (2026-12-26, 2장의 추천안 채택). 코드는 아직 작성하지 않음
- 구현용 상세 계획: [superpowers/plans/2026-12-26-budget-app.md](superpowers/plans/2026-12-26-budget-app.md)
- 환경: Python 3.10 이상, 표준 라이브러리만 (현재 PC: 3.14.3)

## 1. 목표

예외 상황에서도 데이터가 안전한 콘솔 가계부를 만든다. 기능 10개, 제너레이터 스트리밍, 데코레이터 분리, 타입 힌트, 모듈 분리가 모두 평가 대상이며, 만든 사람이 그 이유를 설명할 수 있어야 한다.

## 2. 확정한 결정 사항

### 2-1. "최신순"과 "스트리밍"을 함께 만족하는 방법 (설계의 핵심)

거래 날짜는 입력 순서와 다를 수 있어서, 단순히 파일 끝에 덧붙이면 최신순 출력에 정렬이 필요하다.

| 방식 | 내용 | 장점 | 단점 |
|---|---|---|---|
| **A. 날짜순 파일 유지 + 뒤에서부터 읽기 (추천)** | 저장할 때 날짜 순서 위치에 삽입, 조회는 역방향 줄 제너레이터 | list/search 모두 메모리에 전체를 올리지 않음 | add가 파일 재작성(O(n)), 역방향 읽기 구현 필요 |
| B. 덧붙이기 + 조회 시 정렬 | `heapq.nlargest`(list), `sorted`(search) | 구현이 간단 | search 결과가 많으면 전부 메모리에 올라감 |
| C. 월별 파일 분할 | `transactions/2024-01.jsonl` | 월 요약이 빠름 | 파일 관리·수정이 복잡, 요구 파일명과 달라짐 |

A는 "파일 전체를 한 번에 로드하지 않는다"를 list와 search 모두에서 지킨다. 순서 기준은 `(date, id)`.

### 2-2. 그 밖의 결정

| 항목 | 추천 | 이유 / 대안 |
|---|---|---|
| 저장 포맷 | JSONL | 한 줄씩 읽기 쉽고 tags를 목록으로 저장 가능 / 대안 CSV |
| update 방식 | 옵션 방식(안 A) | 테스트와 문서화가 쉬움 / 대안 대화형(안 B) |
| 빈 카테고리 파일 | 기본값 자동 생성(안 A): food, transport, rent, salary, etc | 첫 실행부터 add 가능 / 대안 안내 후 차단 |
| 사용 중 카테고리 삭제 | 차단, `-replace <이름>`을 주면 거래를 옮기고 삭제 | 두 허용 조건을 모두 충족 |
| 옵션 표기 | `-limit`과 `--limit` 둘 다 인식, 문서는 `-` 기준 | 미션이 "`-`로 통일"이라 하면서 예시는 `--`를 사용함 |
| 도움말 | `-help`, `-h`, `--help` | 모든 명령·하위 명령에 적용 |
| id | `TX-000001`, 순번은 `data/meta.json`에 저장 | 삭제한 id를 재사용하지 않음 |
| export 조건 | `-month`, `-from`, `-to` 중 하나 이상, 함께 주면 모두 적용 | |
| import의 잘못된 행 | 건너뛰고 `skipped` 집계, 행 번호와 이유 출력 | 미등록 카테고리도 건너뜀 |
| 보너스 과제 | 4개 모두 구현 (마지막 단계) | 필수 완료 후 진행 |

## 3. 구조

```
budget_app/
  __main__.py    진입점, 종료 코드
  cli.py         명령·옵션 파싱, 대화형 입력
  models.py      Transaction, Budget (dataclass)
  validators.py  날짜·월·금액·타입 검증
  errors.py      사용자 오류(원인 + 힌트)
  storage.py     JSONL 스트리밍 읽기, 원자적 교체
  repository.py  TransactionRepository, CategoryStore, BudgetStore
  services.py    TransactionService, BudgetService, CSV 입출력
  decorators.py  예외 처리, 실행 로그, 실행 시간 측정
  formatters.py  표 정렬 출력
tests/           unittest
data/            transactions.jsonl, categories.jsonl, budgets.jsonl, meta.json
```

의존 방향: CLI → 서비스 → 저장소 → 모델.

공통 규칙
- 종료 코드: 0 정상 / 1 입력·데이터 오류 / 2 명령 사용법 오류.
- 모든 오류는 `[오류] 원인` + `[힌트] 해결법`. argparse 오류, Ctrl+C, EOF, 파일 권한 오류, 손상된 JSON 줄(행 번호 표시)도 스택트레이스 없이 처리.
- 모든 파일 쓰기: 같은 폴더의 임시 파일 → `os.replace`.
- 로그와 실행 시간은 `data/app.log`에 기록해 화면 출력과 섞지 않는다.

## 4. 단계별 작업

각 단계는 실패하는 테스트 작성 → 구현 → 통과 확인 순서로 진행한다.

| 단계 | 작업 | 요구 ID | 완료 기준 |
|---|---|---|---|
| 0 | 패키지·테스트 골격, `.gitignore`(data/) | C1, C2, C3 | `python -m budget_app -help` 동작 |
| 1 | 모델, 검증, 오류 타입 (타입 힌트) | D1, D2, D3, V1 | 잘못된 날짜·금액·타입 거부 테스트 |
| 2 | 저장소: 스트리밍/역방향 읽기, 원자적 쓰기, 자동 생성, `-data-dir` | S1~S6 | 파일 3종 생성, 쓰기 실패 시 원본 보존 |
| 3 | 데코레이터, 오류 출력, 종료 코드 | X1, X2, X3 | 오류 시 트레이스백 없음, 코드 0 아님 |
| 4 | category add/list/remove | F6, F6a | 중복·없는 이름·사용 중 삭제 처리 |
| 5 | add(대화형), list | F1, F2 | 재입력 흐름, 생성 id 출력, 최신순, `-limit` |
| 6 | search | F3 | 6개 조건 단독·조합, 최신순 |
| 7 | update, delete | F7, F8 | 없는 id 메시지, 날짜 변경 시 순서 유지 |
| 8 | budget set, summary | F4, F5 | 사용률·초과 경고, TOP N, "데이터 없음" |
| 9 | import, export | F9 | 스키마 준수, 건수 출력, 왕복 시 내용 일치 |
| 10 | README와 설명 문서 | R1, G1~G5 | README의 예시 명령을 실제로 실행해 확인 |
| 11 | 보너스: backup, 반복 내역, 표 정렬, 원자성 확인 | B1~B4 | 각 기능 테스트 |
| 12 | 최종 검증 | 전체 | 5장 체크리스트 전부 확인 |

### 세부 사항

- **add**: 날짜·타입·카테고리·금액·메모·태그 순서로 `input()`. 틀린 항목만 다시 묻고, 미등록 카테고리는 목록과 `category add` 안내를 출력.
- **list**: `-limit` 기본값 10. 거래가 없으면 안내 문구.
- **search**: `-q`는 메모 부분 일치, `-tag`는 태그 정확 일치. `-from`이 `-to`보다 뒤면 오류.
- **update**: `-id` 필수, `-date -type -category -amount -memo -tags` 중 하나 이상. 변경값도 add와 같은 검증.
- **summary**: `-month` 필수, `-top` 기본값 3. 예산이 있으면 사용률(%)과 초과 경고.
- **budget**: `set`은 같은 달을 덮어씀. 조회는 summary의 사용률 표시에 더해, 미션의 "설정/조회" 표현에 맞춰 `budget list`를 추가.
- **category**: `add`와 `remove`는 예시처럼 카테고리명을 대화형으로 입력받는다. 결과(추가됨·삭제됨·이미 있음·사용 중)를 항상 출력.
- **CSV**: UTF-8, 헤더 `date,type,category,amount,memo,tags`. tags는 쉼표 구분. 필수 헤더가 없으면 전체 거부. 엑셀의 BOM 파일도 읽는다. import는 유효한 행을 모아 한 번에 병합해 저장.
- **backup**: `data/backups/<타임스탬프>/`에 데이터 파일 복사.
- **반복 내역**: `recurring add/list/remove`, `recurring apply -month YYYY-MM`. 같은 달에 두 번 적용해도 중복 생성하지 않고, 31일처럼 없는 날짜는 말일로 처리.

## 5. 누락 방지 체크리스트

| ID | mission.md 요구 | 단계 |
|---|---|---|
| F1 | add: 대화형 입력, 성공 메시지 + id | 5 |
| F2 | list: `-limit`(기본값), 최신순, 스트리밍 | 5 |
| F3 | search: `-from/-to -category -type -q -tag`, 최신순, 스트리밍 | 6 |
| F4 | summary: `-month`, `-top`, 총수입·총지출·잔액, 데이터 없음 | 8 |
| F5 | budget set, 영구 저장, 사용률·초과 경고 | 8 |
| F6 | category add/list/remove | 4 |
| F6a | 사용 중 카테고리 삭제 차단 또는 대체 | 4 |
| F7 | update `-id`, 방식 문서에 고정, 없는 id 처리 | 7 |
| F8 | delete `-id`, 없는 id 처리 | 7 |
| F9 | import `-from`, export `-out` + 조건 필수, CSV 스키마, 처리 건수 | 9 |
| C1 | `python -m budget_app <command> [options]` | 0 |
| C2 | 모든 명령 `-help` | 0, 각 단계 |
| C3 | 옵션 표기 `-` 통일 | 0, 각 단계 |
| D1 | 필드: id, type, date, amount, category, memo, tags | 1 |
| D2 | dataclass, 클래스 2개 이상 | 1, 2 |
| D3 | 타입 힌트 | 전 단계 |
| V1 | 날짜·금액·타입·카테고리 검증, 재입력 또는 오류 | 1, 5 |
| S1 | JSONL 또는 CSV 중 하나 | 2 |
| S2 | 저장 파일 3개 이상, 영구 저장 | 2 |
| S3 | 기본 `./data`, `-data-dir`로 변경 | 2 |
| S4 | 파일 없으면 자동 생성 또는 안내 | 2 |
| S5 | 빈 카테고리 파일 동작 명확화 | 2, 4 |
| S6 | update/delete의 임시 파일 + 원자적 교체 | 2, 7 |
| X1 | 데코레이터 1개 이상 구현·적용 | 3 |
| X2 | 원인 + 힌트 출력, 스택트레이스 금지 | 3 |
| X3 | 종료 코드 0 / 0 아님 | 3 |
| M1 | 모듈 3개 이상, 계층 분리 | 0~9 |
| L1 | 표준 라이브러리만 | 전 단계 |
| P1 | Python 3.10 이상 (3.10에서 없는 문법 금지) | 전 단계, 12 |
| R1 | README: 실행 방법, 저장 위치·형식, 명령 예시, CSV 스키마 | 10 |
| G1 | 설명: 파일 기반 CRUD·검색·요약·입출력 | 10 |
| G2 | 설명: 계층별 책임 | 10 |
| G3 | 설명: yield 스트리밍의 이유와 동작 | 10 |
| G4 | 설명: 데코레이터 분리의 구조와 이유 | 10 |
| G5 | 설명: 타입 힌트의 이점 (실제 코드 예) | 10 |
| B1 | 타임스탬프 백업 | 11 |
| B2 | 반복 내역 | 11 |
| B3 | 표 정렬 출력 | 11 |
| B4 | 저장 원자성 강화 | 2, 11 |

## 6. 미션 문서에서 확인할 점

- 상단의 "문제기술", "기술적 설명" 아래가 비어 있고, 번호 **4번 항목이 없다**(5번은 두 번 나옴). "Test Case" 아래에는 참고 예시만 있다. 원본에 내용이 더 있었다면 복사 중 빠졌을 수 있으니 확인이 필요하다.
