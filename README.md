# a2-1: 용돈 기입장 (budget_app)

파일에 저장하는 콘솔 가계부입니다. 구조와 설계 이유는 [docs/concepts.md](docs/concepts.md)에 정리했습니다.

- [프로젝트 목표 달성 결과](#프로젝트-목표-달성-결과) · [보너스 과제 달성 결과](#보너스-과제-달성-결과)
- [실행 방법](#실행-방법) · [저장 파일](#저장-파일) · [명령 예시](#명령-예시) · [CSV 스키마](#csv-스키마-importexport-공통) · [테스트](#테스트)

## 프로젝트 목표 달성 결과

[미션 문서](docs/mission.md)의 과제 목표 5가지와 최종 결과물 10가지 기능을 구현했습니다. 아래 화면은 프로그램을 실제로 실행해 나온 출력을 이미지로 만든 것입니다 (Windows, Python 3.14.3).

| 과제 목표 | 결과 | 근거 |
|---|---|---|
| 파일 기반 영구 저장, CRUD·검색·요약·입출력 | 달성 | [목표 1](#목표-1-파일-기반-저장과-crud검색요약입출력) |
| 모듈 구조화와 계층별 책임 | 달성 | [목표 2](#목표-2-모듈-구조와-계층별-책임) |
| `yield` 제너레이터 스트리밍 | 달성 | [목표 3](#목표-3-제너레이터-스트리밍) |
| 데코레이터로 공통 관심사 분리 | 달성 | [목표 4](#목표-4-데코레이터로-공통-관심사-분리) |
| 타입 힌트로 입출력 계약 명시 | 달성 | [목표 5](#목표-5-타입-힌트) |

### 목표 1. 파일 기반 저장과 CRUD·검색·요약·입출력

거래, 카테고리, 예산을 각각 JSONL 파일에 저장해 프로그램을 종료해도 유지됩니다.

**거래 추가와 목록** (`add`, `list`)

![add로 거래를 추가하고 list로 최신순 4건을 출력한 화면](docs/images/01-add-list.png)

**검색, 수정, 삭제** (`search`, `update`, `delete`)

![search, update, delete 실행과 없는 id 삭제 오류 화면](docs/images/02-search-update-delete.png)

**예산, 월별 요약, 카테고리** (`budget`, `summary`, `category`)

![예산 초과 경고가 있는 월별 요약과 카테고리 추가, 사용 중 삭제 차단 화면](docs/images/03-budget-summary-category.png)

**내보내기, 가져오기, 저장 파일, 백업** (`export`, `import`, `backup`)

![CSV 내보내기와 가져오기, 데이터 폴더의 파일 목록, 백업 화면](docs/images/04-export-import.png)

### 목표 2. 모듈 구조와 계층별 책임

```
cli.py ──▶ services.py ──▶ repository.py ──▶ storage.py
```

| 계층 | 파일 | 책임 |
|---|---|---|
| CLI | `cli.py`, `formatters.py` | 옵션 해석, 대화형 입력, 출력 |
| 서비스 | `services.py`, `recurring.py`, `csv_io.py` | 업무 규칙 (등록된 카테고리만 허용, 사용 중 삭제 차단 등) |
| 저장소 | `repository.py`, `storage.py` | 파일 읽기·쓰기, 저장 순서, 원자적 교체 |
| 모델 | `models.py`, `validators.py`, `errors.py` | 데이터 구조, 검증, 오류 타입 |

### 목표 3. 제너레이터 스트리밍

거래 파일은 날짜순으로 저장하고, `read_jsonl_reverse`가 파일 끝에서부터 `yield`로 한 건씩 넘깁니다. `list`는 필요한 건수만 읽고 멈춥니다.

아래는 거래 10만 건을 만들어 저장소 함수로 직접 잰 결과입니다. 시간은 PC에 따라 달라집니다.

![10만 건에서 최신 3건 읽기와 전체 읽기의 시간, 메모리 비교](docs/images/06-streaming.png)

한계: 최신순 파일을 유지하려고 거래를 저장할 때마다 파일 전체를 다시 씁니다.

### 목표 4. 데코레이터로 공통 관심사 분리

예외 처리, 실행 로그, 시간 측정은 `decorators.py`에 있고, `cli.py`의 `command()`가 모든 명령에 적용합니다.

```python
HANDLERS[name] = handle_errors(log_call(measure_time(function)))
```

그래서 오류는 스택트레이스 없이 원인과 힌트로 나오고, 실행 기록과 시간은 `data/app.log`에 남습니다.

![잘못된 날짜와 금액의 재입력, 사용법 오류, 실행 로그 화면](docs/images/05-errors-log.png)

### 목표 5. 타입 힌트

실제 코드의 서명입니다.

```python
TxType = Literal["income", "expense"]                                 # models.py
def get(self, tx_id: str) -> Transaction | None: ...                  # repository.py
def iter_newest(self) -> Iterator[Transaction]: ...                   # repository.py
def handle_errors(function: Callable[P, int]) -> Callable[P, int]: ...  # decorators.py
```

- `TxType`: 타입에 `income`, `expense` 두 값만 들어간다는 것이 드러납니다.
- `Transaction | None`: 없는 id를 호출하는 쪽에서 처리해야 함을 알립니다.
- `Iterator`: 한 번만 순회하는 스트림이라는 뜻입니다.
- `ParamSpec`(`P`): 데코레이터를 거쳐도 원래 함수의 인자 형식이 유지됩니다.

타입 힌트는 실행 중에 강제되지 않으므로, 입력과 파일 값은 따로 검증합니다. mypy 같은 타입 검사기는 실행하지 않았습니다.

### 최종 결과물과 조건

| 기능 | 명령 | 상태 |
|---|---|---|
| 추가 / 목록 / 검색 | `add`, `list`, `search` | 완료 |
| 월별 요약 / 예산 | `summary`, `budget` | 완료 |
| 카테고리 / 수정 / 삭제 | `category`, `update`, `delete` | 완료 |
| 가져오기 / 내보내기 | `import`, `export` | 완료 |
| [보너스 4개](#보너스-과제-달성-결과) | `backup`, `recurring` | 완료 |

| 제약 | 결과 |
|---|---|
| 표준 라이브러리만 사용 | 충족 |
| 저장 파일 3개 이상 | 충족 (`transactions`, `categories`, `budgets`) |
| 옵션은 `-`, 모든 명령에 `-help` | 충족 |
| 스택트레이스 없이 원인+힌트, 오류 시 0이 아닌 종료 코드 | 충족 |
| Python 3.10 이상 | 3.10 문법 검사만 통과. 3.10에서의 실행은 확인하지 못함 |

자동 테스트 76개가 통과합니다.

![unittest 76개 통과 화면](docs/images/07-tests.png)

## 보너스 과제 달성 결과

선택 과제 4개를 모두 구현했습니다.

| 보너스 과제 | 결과 | 핵심 코드 | 확인 테스트 |
|---|---|---|---|
| 백업 | 달성 | `backup.py`의 `create_backup` | `tests/test_backup.py` |
| 반복 내역 | 달성 | `recurring.py`의 `apply_month` | `tests/test_recurring.py` |
| 출력 테이블 정렬 | 달성 | `formatters.py`의 `pad`, `format_row` | `tests/test_add_list.py` |
| 저장 원자성 강화 | 달성 | `storage.py`의 `atomic_writer` | `tests/test_storage.py` |

### 백업

`backup`을 실행하면 `data/backups/<연월일-시분초>/`에 데이터 파일(`*.jsonl`, `meta.json`)을 복사합니다. 같은 초에 두 번 실행해도 `-1`, `-2`를 붙여 앞의 백업을 덮어쓰지 않습니다. 실행 화면은 [목표 1의 마지막 이미지](docs/images/04-export-import.png)에 있습니다.

복구는 자동 명령이 없고, 백업 폴더의 파일을 저장 폴더로 복사합니다. `categories.jsonl`이 손상된 상태에서는 `backup`이 실행되지 않으므로 문제가 생기기 전에 만들어 두어야 합니다.

### 반복 내역

월급이나 월세를 규칙으로 등록하고 `recurring apply -month`로 해당 월에 생성합니다.

![반복 규칙 등록, 목록, 같은 달 두 번 적용, 생성된 거래 화면](docs/images/08-recurring.png)

- 31일로 등록한 규칙은 2024년 2월에 말일인 29일로 생성됩니다.
- 같은 달에 다시 적용하면 `건너뜀`으로 처리해 중복되지 않습니다.
- 거래와 규칙을 저장하는 사이에 실패해도, 거래 id를 규칙에 먼저 적어 두므로 다시 실행할 때 중복 생성하지 않습니다.
- 규칙만 사용하는 카테고리도 삭제를 막습니다.

### 출력 테이블 정렬

외부 라이브러리 없이 문자열 채우기로 열을 맞춥니다. 한글처럼 두 칸을 차지하는 문자는 `unicodedata.east_asian_width`로 폭을 계산합니다. 폭을 고정했기 때문에 전체를 모으지 않고 한 줄씩 출력합니다. 그래서 고정 폭보다 긴 카테고리 이름은 그 줄의 열이 밀립니다. 정렬된 모습은 [목록 화면](docs/images/01-add-list.png)에서 볼 수 있습니다.

### 저장 원자성 강화

데이터 파일 저장과 CSV 내보내기는 같은 폴더의 임시 파일에 모두 쓰고 `flush`, `fsync`를 한 뒤 `os.replace`로 교체합니다. `test_failed_write_keeps_original` 테스트가 쓰기 도중 실패해도 원본이 그대로이고 임시 파일이 남지 않는 것을 확인합니다.

원자성은 파일 하나 단위입니다. 여러 파일을 함께 바꾸는 작업을 하나로 묶지는 않습니다.

## 실행 방법

- Python 3.10 이상, 표준 라이브러리만 사용 (설치할 패키지 없음)
- 저장소 루트에서 실행합니다.

```
python -m budget_app <command> [options]
python -m budget_app -help
python -m budget_app <command> -help
```

- 옵션은 `-limit`처럼 `-`로 씁니다. `--limit`도 같은 뜻으로 인식합니다.
- `-data-dir <폴더>`로 저장 폴더를 바꿉니다 (기본 `./data`). 명령 앞뒤 어디에 써도 됩니다.
- 종료 코드: `0` 정상, `1` 입력·데이터 오류, `2` 명령 사용법 오류.
- 오류는 `[오류] 원인`, `[힌트] 해결법`으로 출력합니다.

## 저장 파일

처음 실행하면 저장 폴더에 자동으로 만듭니다. 형식은 JSONL(한 줄에 JSON 하나), UTF-8입니다.

| 파일 | 내용 | 한 줄 예시 |
|---|---|---|
| `transactions.jsonl` | 거래 (날짜, id 순번 오름차순) | `{"id": "TX-000001", "type": "expense", "date": "2024-01-15", "amount": 45000, "category": "food", "memo": "점심", "tags": ["meal"]}` |
| `categories.jsonl` | 카테고리. 비어 있으면 `food, transport, rent, salary, etc` 생성 | `{"name": "food"}` |
| `budgets.jsonl` | 월 예산 | `{"month": "2024-01", "amount": 500000}` |
| `recurring.jsonl` | 반복 규칙 (첫 등록 때 생성) | `{"id": "RC-0001", "type": "expense", "day": 31, "amount": 150000, "category": "rent", "memo": "월세", "tags": [], "applied": ["2024-02"]}` |
| `meta.json` | 다음 거래 번호. 삭제한 id는 다시 쓰지 않음 | `{"next_seq": 2}` |
| `app.log` | 실행 로그와 실행 시간 | |
| `backups/` | `backup` 명령이 만든 복사본 | |

파일을 고칠 때는 임시 파일에 모두 쓴 뒤 원본을 교체하므로, 중간에 실패해도 원본이 남습니다.

## 명령 예시

### 거래 추가 (대화형)

```
$ python -m budget_app add
날짜(YYYY-MM-DD): 2024-01-15
타입(income/expense): expense
카테고리: food
금액(양수): 45000
메모(선택): 점심
태그(쉼표로 구분, 없으면 엔터): meal
[저장 완료] id=TX-000001
```

잘못 입력한 항목은 그 항목만 다시 묻습니다.

### 목록과 검색 (최신순)

```
python -m budget_app list -limit 3
python -m budget_app search -from 2024-01-01 -to 2024-01-31
python -m budget_app search -category food -type expense -q 점심 -tag meal
```

`-limit` 기본값은 10입니다. 검색 조건은 모두 만족해야 하며, `-q`는 메모 부분 일치, `-tag`는 태그 정확 일치입니다.

```
TX-000001 | 2024-01-15 | expense | food       |      45000 | 점심 #meal
```

### 수정과 삭제

**update는 옵션 방식으로 고정합니다.** 바꿀 항목만 지정하며, 모든 값이 검증을 통과해야 저장합니다.

```
python -m budget_app update -id TX-000001 -amount 50000 -memo "점심 회식"
python -m budget_app delete -id TX-000001
```

수정 가능한 항목: `-date -type -category -amount -memo -tags` (`-memo ""`, `-tags ""`는 비우기).

### 예산과 월별 요약

```
python -m budget_app budget set -month 2024-01 -amount 500000
python -m budget_app budget list
python -m budget_app summary -month 2024-01 -top 3
```

```
총 수입: 3000000원
총 지출: 215000원
잔액: 2785000원
예산: 500000원 (사용률 43.0%)

지출 TOP 3
1) rent 150000원
2) food 45000원
3) transport 20000원
```

지출이 예산보다 많으면 `[경고] 예산을 N원 초과했습니다.`를 출력합니다. 거래가 없는 달은 `데이터 없음`입니다.

### 카테고리

`add`와 `remove`는 카테고리명을 입력받습니다.

```
python -m budget_app category add
python -m budget_app category list
python -m budget_app category remove
python -m budget_app category remove -replace etc
```

거래나 반복 규칙이 사용 중인 카테고리는 삭제를 막습니다. `-replace`를 주면 옮긴 뒤 삭제합니다.

### 내보내기와 가져오기

```
python -m budget_app export -out export.csv -month 2024-01
python -m budget_app export -out export.csv -from 2024-01-01 -to 2024-03-31
python -m budget_app import -from export.csv
```

`export`는 `-month`, `-from`, `-to` 중 하나 이상이 필요하며, 함께 주면 모두 적용합니다. `import`는 거래에 새 id를 붙이므로 같은 파일을 두 번 가져오면 두 번 등록됩니다.

### 백업과 반복 내역

```
python -m budget_app backup
python -m budget_app recurring add
python -m budget_app recurring list
python -m budget_app recurring apply -month 2024-02
python -m budget_app recurring remove -id RC-0001
```

`apply`는 같은 규칙을 같은 달에 한 번만 생성하며, 도중에 실패했다면 다시 실행해도 중복되지 않습니다. 31일처럼 그 달에 없는 날짜는 말일로 넣습니다. 백업을 복구하려면 `backups/<시각>/`의 파일을 저장 폴더로 복사합니다.

## CSV 스키마 (import/export 공통)

UTF-8, 첫 줄은 헤더입니다.

| column | required | 설명 |
|---|---|---|
| date | Y | YYYY-MM-DD |
| type | Y | income / expense |
| category | Y | 등록된 카테고리 |
| amount | Y | 양수 정수 |
| memo | N | 문자열 |
| tags | N | 쉼표(,) 구분 문자열 |

잘못된 행은 건너뛰고 행 번호와 이유를 알려 줍니다. 필수 열이 없거나 파일을 읽을 수 없으면 아무것도 저장하지 않습니다. 엑셀에서는 "CSV UTF-8"로 저장하세요.

## 테스트

```
python -m unittest discover -s tests -t . -v
```
