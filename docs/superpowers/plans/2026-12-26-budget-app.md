# budget_app Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 예외 상황에서도 데이터가 안전한 콘솔 가계부 `budget_app`을 만든다.

**Architecture:** CLI → 서비스 → 저장소 → 모델의 단방향 계층. 거래 파일은 `(date, id 순번)` 오름차순 JSONL로 유지하고, 조회는 뒤에서부터 읽는 제너레이터, 쓰기는 임시 파일 + `os.replace`로 한다.

**Tech Stack:** Python 3.10+, 표준 라이브러리만(argparse, dataclasses, json, csv, heapq, logging), 테스트는 unittest.

**Spec:** [docs/plan.md](../../plan.md), [docs/mission.md](../../mission.md)

## Global Constraints

- Python 3.10 이상. `datetime.UTC`, `typing.Self`, `except*`, `tomllib` 사용 금지.
- 표준 라이브러리만 사용. `pip install` 금지.
- 모든 옵션은 `-name`과 `--name`을 함께 등록하고 문서는 `-name` 기준. 도움말은 `-h -help --help`.
- 종료 코드: 0 정상 / 1 입력·데이터 오류 / 2 명령 사용법 오류.
- 오류는 stderr에 `[오류] 원인`, `[힌트] 해결법` 두 줄. 스택트레이스 출력 금지.
- 저장 형식 JSONL, UTF-8, 줄바꿈 `\n`, `ensure_ascii=False`. 기본 폴더 `./data`, `-data-dir`로 변경.
- 거래 파일 전체를 리스트로 만들지 않는다(list, search, summary, update, delete, export).
- 모든 함수에 타입 힌트.
- 테스트 실행: `python -m unittest discover -s tests -t . -v`

## Review Focus

1. 손상되거나 손으로 고친 데이터 줄 → 파일명·행 번호를 알려 주고 원본을 덮어쓰지 않는다 (Task 3).
2. 엑셀이 cp949로 저장한 CSV를 import → 읽기 오류 안내, 0건 저장 (Task 11).
3. `export -out`이 데이터 파일을 가리킴 → 거부 (Task 11).
4. 콘솔이 표현하지 못하는 문자(이모지 메모) 출력 → 죽지 않고 대체 문자 출력 (Task 7).
5. 반복 내역 규칙만 사용하는 카테고리 삭제 → 거래와 똑같이 차단 (Task 13).

## File Structure

| 파일 | 책임 |
|---|---|
| `budget_app/__init__.py`, `__main__.py` | 패키지, `sys.exit(main())` |
| `budget_app/cli.py` | 파서, `main`, 명령 핸들러, 대화형 입력 |
| `budget_app/errors.py` | `AppError` |
| `budget_app/models.py` | dataclass |
| `budget_app/validators.py` | 문자열 → 검증된 값 |
| `budget_app/storage.py` | JSONL 읽기/원자적 쓰기 |
| `budget_app/repository.py` | 거래·카테고리·예산 저장소 |
| `budget_app/services.py` | 업무 규칙 |
| `budget_app/csv_io.py` | import/export |
| `budget_app/decorators.py` | 예외 처리, 실행 로그, 시간 측정 |
| `budget_app/formatters.py` | 표 정렬 출력 |
| `budget_app/backup.py`, `recurring.py` | 보너스 |
| `tests/__init__.py`, `tests/helpers.py`, `tests/test_*.py` | 테스트 |

## 공통 작업 순서

각 Task는 아래 다섯 단계를 그대로 따른다. 각 Task의 체크박스가 이 단계들이다.

1. **Test:** 적힌 테스트를 작성한다.
2. **Fail:** 테스트 명령을 실행해 새 테스트가 실패하는지 확인한다.
3. **Code:** Interfaces대로 구현한다.
4. **Pass:** 전체 테스트가 `OK`인지 확인한다.
5. **Commit:** 해당 Task의 파일만 `git add` 후 적힌 메시지로 커밋한다.

---

### Task 1: 골격과 명령 파서 (C1, C2, C3)

**Files:** Create `budget_app/__init__.py`, `__main__.py`, `cli.py`, `tests/__init__.py`, `tests/helpers.py`, `tests/test_cli.py`, `.gitignore`(`data/`, `__pycache__/`)

**Interfaces — Produces:**
- `cli.build_parser() -> argparse.ArgumentParser`
- `cli.main(argv: list[str] | None = None) -> int`
- `tests.helpers.run_cli(args: list[str], data_dir: Path, inputs: list[str] = []) -> tuple[int, str, str]` — `-data-dir`를 붙여 `main`을 호출하고 `builtins.input`, stdout, stderr를 가로챈다. 입력이 소진되면 `EOFError`.

구현 결정:
- `BudgetParser(ArgumentParser)`: `add_help=False`, `allow_abbrev=False`, `-h -help --help`를 직접 등록. `error()`는 오류 두 줄 출력 후 종료 코드 2.
- `-data-dir`은 최상위와 모든 하위 파서에 등록(`default=argparse.SUPPRESS`)해 앞뒤 어디에 써도 된다.
- 명령: `add list search summary update delete import export backup`, `category {add,list,remove}`, `budget {set,list}`, `recurring {add,list,remove,apply}`. 핸들러가 없는 명령은 "준비 중" `AppError`.
- `main`은 `SystemExit`를 잡아 코드를 반환한다.

**Tests:**
```python
def test_help_on_every_command(self):
    for cmd in ([], ["add"], ["list"], ["category", "add"], ["budget", "set"], ["recurring", "apply"]):
        for flag in ("-help", "--help"):
            code, out, _ = run_cli([*cmd, flag], self.dir)
            self.assertEqual(code, 0); self.assertIn("usage", out)

def test_unknown_option_is_usage_error(self):
    code, _, err = run_cli(["list", "-nope"], self.dir)
    self.assertEqual(code, 2); self.assertIn("[힌트]", err); self.assertNotIn("Traceback", err)

def test_module_runs(self):  # subprocess: python -m budget_app -help
    self.assertEqual(result.returncode, 0)
```

- [ ] Test  - [ ] Fail  - [ ] Code  - [ ] Pass  - [ ] Commit `feat: CLI skeleton`

### Task 2: 모델, 검증, 오류 (D1, D2, D3, V1)

**Files:** Create `errors.py`, `models.py`, `validators.py`, `tests/test_models.py`

**Interfaces — Produces:**
- `class AppError(Exception)`: `__init__(self, cause: str, hint: str)`, 속성 `cause`, `hint`
- `TxType = Literal["income", "expense"]`
- `@dataclass(frozen=True) Transaction(id: str, type: TxType, date: str, amount: int, category: str, memo: str = "", tags: tuple[str, ...] = ())` — `sort_key -> tuple[str, int]`(날짜, id 숫자), `to_dict() -> dict[str, object]`, `from_dict(d) -> Transaction`
- `@dataclass(frozen=True) Budget(month: str, amount: int)`
- `parse_date(s: str) -> str`, `parse_month(s: str) -> str`, `parse_amount(s: str) -> int`, `parse_type(s: str) -> TxType`, `parse_name(s: str) -> str`, `parse_tags(s: str) -> tuple[str, ...]`, `parse_positive_int(s: str) -> int` — 실패 시 `AppError`

**Tests:**
```python
for bad in ("2024-13-40", "2024-02-30", "20240115", "2024-1-5", ""):  # parse_date → AppError
for bad in ("0", "-5", "1.5", "1,000", "abc", ""):                    # parse_amount → AppError
assert parse_type(" Expense ") == "expense"                            # "xx" → AppError
assert parse_tags("meal, ,lunch,meal") == ("meal", "lunch")
assert Transaction.from_dict(tx.to_dict()) == tx
assert tx("TX-1000000").sort_key > tx("TX-999999").sort_key            # 같은 날짜
```
날짜·월은 `\d{4}-\d{2}-\d{2}`, `\d{4}-\d{2}` 정규식을 먼저 통과해야 한다.

- [ ] Test  - [ ] Fail  - [ ] Code  - [ ] Pass  - [ ] Commit `feat: models and validation`

### Task 3: JSONL 저장 계층 (S1, S6, B4)

**Files:** Create `storage.py`, `tests/test_storage.py`

**Interfaces — Produces:**
- `read_jsonl(path: Path) -> Iterator[dict[str, object]]` — 파일 없으면 빈 결과, 빈 줄 무시, 손상 줄은 `AppError`(파일명, 행 번호)
- `read_jsonl_reverse(path: Path, block_size: int = 4096) -> Iterator[dict[str, object]]`
- `write_jsonl(path: Path, rows: Iterable[dict[str, object]]) -> None`
- `atomic_writer(path: Path) -> ContextManager[TextIO]` — 같은 폴더의 임시 파일에 쓰고 `flush`+`fsync` 후 `os.replace`, 예외 시 임시 파일 삭제. CSV export도 사용.

구현 결정: 역방향 읽기는 파일 끝에서 블록 단위로 `seek`, `b"\n"`으로 나눈 뒤 완성된 줄만 디코딩한다(한글이 블록 경계에 걸려도 안전). Windows는 열린 파일을 교체할 수 없으므로, `rows`가 `path`를 읽는 제너레이터라면 끝까지 소진해 닫힌 뒤에 `os.replace`가 실행되어야 한다.

**Tests:**
```python
# 역방향: 한글 memo 50줄, block_size=7 → list(reverse) == list(reversed(forward))
# 마지막 줄바꿈이 없는 파일도 마지막 줄을 읽는다
# 원자성: rows 제너레이터가 중간에 RuntimeError → 원본 내용 그대로, 폴더에 임시 파일 없음
# 자기 자신 재작성: write_jsonl(p, read_jsonl(p)) 가 성공하고 내용 동일
# 손상: 2행이 '{"id":' → AppError.cause에 파일명과 "2" 포함
```

- [ ] Test  - [ ] Fail  - [ ] Code  - [ ] Pass  - [ ] Commit `feat: streaming JSONL storage`

### Task 4: 저장소 (S2, S3, S4, S5, D2)

**Files:** Create `repository.py`, `tests/test_repository.py`

**Interfaces — Consumes:** Task 2, 3. **Produces:**
- `TransactionRepository(data_dir: Path)`: `iter_oldest() -> Iterator[Transaction]`, `iter_newest() -> Iterator[Transaction]`, `reserve_ids(count: int) -> list[str]`, `add_many(txs: list[Transaction]) -> None`, `get(tx_id: str) -> Transaction | None`, `replace(tx: Transaction) -> bool`, `delete(tx_id: str) -> bool`, `uses_category(name: str) -> bool`, `rename_category(old: str, new: str) -> int`
- `CategoryStore(data_dir)`: `list_all() -> list[str]`, `exists(name) -> bool`, `add(name) -> bool`, `remove(name) -> bool`
- `BudgetStore(data_dir)`: `set(budget: Budget) -> None`, `get(month: str) -> Budget | None`, `list_all() -> list[Budget]`
- `init_data_dir(data_dir: Path) -> list[str]` — 만든 파일명 목록. `DEFAULT_CATEGORIES = ("food", "transport", "rent", "salary", "etc")`

구현 결정:
- `add_many`: `heapq.merge(self.iter_oldest(), sorted(txs, key=...), key=...)`를 `write_jsonl`에 넘긴다. `replace`는 옛 항목을 뺀 스트림에 새 항목을 병합한다.
- 대상 id가 없으면 `replace`/`delete`는 파일을 다시 쓰지 않고 `False`.
- `reserve_ids`는 `meta.json`(`{"next_seq": n}`)을 거래보다 **먼저** 원자적으로 갱신한다(번호가 비는 것은 허용, 재사용은 불가). `meta.json`이 없으면 기존 최대 번호 + 1.
- `init_data_dir`: `transactions/categories/budgets.jsonl`을 만들고, 카테고리 파일이 비어 있으면 기본값을 채운다.

**Tests:**
```python
# init: 파일 3개 생성, 카테고리 == 기본 5개, 두 번째 호출은 [] 반환
# 날짜 01-15, 01-10, 01-20 순으로 추가 → iter_newest 날짜가 20,15,10
# 같은 날짜는 나중 id가 먼저
# 마지막 id 삭제 후 reserve_ids(1) 은 새 번호
# replace로 날짜 변경 → 순서 유지
# 없는 id delete → False, 파일 mtime_ns 불변
# 예산 같은 달 재설정 → 1건, 새 금액
```

- [ ] Test  - [ ] Fail  - [ ] Code  - [ ] Pass  - [ ] Commit `feat: repositories`

### Task 5: 데코레이터와 오류 처리 (X1, X2, X3)

**Files:** Create `decorators.py`, `tests/test_decorators.py`; Modify `cli.py`

**Interfaces — Produces:**
- `handle_errors`, `log_call`, `measure_time`: `Callable[P, int] -> Callable[P, int]` (`ParamSpec`, `functools.wraps`)
- `setup_logging(data_dir: Path) -> None`, `close_logging() -> None` — 로거 `budget_app`, 파일 `data/app.log`

구현 결정:
- 핸들러마다 `@handle_errors` → `@log_call` → `@measure_time` 순으로 적용.
- `handle_errors`가 잡는 것: `AppError`, `KeyboardInterrupt`/`EOFError`("입력이 중단되었습니다"), `UnicodeDecodeError`(UTF-8 안내), `OSError`(경로·권한 안내), 그 밖의 `Exception`(화면은 두 줄, 트레이스백은 `app.log`에만). 모두 1 반환.
- `main`은 핸들러 실행 전에 `init_data_dir`을 호출하고, 만든 파일이 있으면 `[안내]` 한 줄을 stderr에 출력한다. 이 초기화의 오류도 `handle_errors` 안에서 처리하고, `finally`에서 `close_logging()`.

**Tests:**
```python
# AppError("c","h") → 1, stderr == "[오류] c\n[힌트] h\n"
# RuntimeError, EOFError, PermissionError → 1, "Traceback" 없음
# 정상 함수 → 반환값 그대로, __name__ 유지, app.log에 함수명과 "ms"
# -data-dir 이 일반 파일 경로 → 코드 1
```

- [ ] Test  - [ ] Fail  - [ ] Code  - [ ] Pass  - [ ] Commit `feat: decorators and error handling`

### Task 6: 카테고리 관리 (F6, F6a)

**Files:** Create `services.py`, `tests/test_category.py`; Modify `cli.py`

**Interfaces — Produces:** `TransactionService(repo: TransactionRepository, categories: CategoryStore)`: `add_category(name: str) -> None`, `remove_category(name: str, replace: str | None = None) -> int`(옮긴 거래 수)

구현 결정: `category add`, `category remove`는 `카테고리명: ` 프롬프트로 입력. `remove`의 옵션은 `-replace <이름>`. 사용 중이고 `-replace`가 없으면 `AppError`(힌트에 `-replace` 안내). 대체 대상은 존재해야 하고 삭제 대상과 달라야 한다. 거래를 먼저 옮기고 카테고리를 지운다.

**Tests:**
```python
# add "pet" → "[저장 완료] category=pet", list에 "- pet"
# 중복 add → 1 / 없는 이름 remove → 1 / 빈 이름 → 1
# 사용 중 remove → 1, 카테고리와 거래 그대로
# remove -replace etc → 0, 거래 category == "etc", "[삭제 완료] category=food"
# -replace 가 없는 이름이거나 자기 자신 → 1
```

- [ ] Test  - [ ] Fail  - [ ] Code  - [ ] Pass  - [ ] Commit `feat: category commands`

### Task 7: add, list, 표 정렬 (F1, F2, B3)

**Files:** Create `formatters.py`, `tests/test_add_list.py`; Modify `services.py`, `cli.py`

**Interfaces — Produces:**
- `TransactionService.add(type: TxType, date: str, amount: int, category: str, memo: str = "", tags: tuple[str, ...] = ()) -> Transaction`
- `TransactionService.recent(limit: int) -> Iterator[Transaction]` — `itertools.islice(iter_newest(), limit)`
- `format_row(tx: Transaction) -> str`, `pad(text: str, width: int) -> str`(`unicodedata.east_asian_width`로 한글 2칸)
- `cli.prompt_until(label: str, parse: Callable[[str], T]) -> T` — `AppError`면 두 줄 출력 후 같은 항목 재입력

구현 결정: 프롬프트는 미션 예시 그대로(`날짜(YYYY-MM-DD): `, `타입(income/expense): `, `카테고리: `, `금액(양수): `, `메모(선택): `, `태그(쉼표로 구분, 없으면 엔터): `). 미등록 카테고리는 목록과 `category add` 안내를 힌트에 담는다. 행 형식은 `id | date | type | category | amount | memo #tag`, 고정 폭(열 너비 계산을 위해 전체를 모으지 않는다). `-limit` 기본 10. `main` 시작 시 stdout/stderr를 `errors="replace"`로 재설정(`reconfigure`가 있을 때만).

**Tests:**
```python
# add 정상 → "[저장 완료] id=TX-000001"
# inputs에 "2024-13-40" 먼저 → "[오류] 날짜" 출력 후 재입력으로 성공
# 미등록 카테고리, 금액 0, 타입 xx → 각각 재입력
# 입력 중 EOF → 1, 거래 0건
# list -limit 2 → 최신 2건, 순서 확인 / 거래 없음 → "데이터 없음" / -limit 0 → 1
# 스트리밍: 앞쪽 줄이 손상된 파일에서 list -limit 1 이 성공 (뒤에서만 읽음)
# cp949 TextIOWrapper를 stdout으로 두고 memo "🍜" 를 list → 0
# pad("점심", 6) == "점심  "
```

- [ ] Test  - [ ] Fail  - [ ] Code  - [ ] Pass  - [ ] Commit `feat: add and list`

### Task 8: search (F3)

**Files:** Create `tests/test_search.py`; Modify `models.py`, `services.py`, `cli.py`

**Interfaces — Produces:**
- `@dataclass(frozen=True) SearchFilter(date_from, date_to, category, type, query, tag)` 모두 `... | None = None`, `matches(tx: Transaction) -> bool`
- `TransactionService.search(f: SearchFilter) -> Iterator[Transaction]` — `filter(f.matches, iter_newest())`

구현 결정: 옵션 `-from -to -category -type -q -tag`(`dest="date_from"`, `"date_to"`). `-q`는 메모 부분 일치(`casefold`), `-tag`는 정확 일치. 기간은 양 끝 포함, `from > to`는 오류. 조건이 없으면 전체. 결과 없음은 "데이터 없음".

**Tests:** 6개 조건 각각 단독, 전부 조합(AND), 경계일 포함, `-from 2024-02-01 -to 2024-01-01` → 1, 결과 최신순, `search`가 제너레이터(`inspect.isgenerator` 또는 `iter(x) is x`).

- [ ] Test  - [ ] Fail  - [ ] Code  - [ ] Pass  - [ ] Commit `feat: search`

### Task 9: update, delete (F7, F8)

**Files:** Create `tests/test_update_delete.py`; Modify `services.py`, `cli.py`

**Interfaces — Produces:** `TransactionService.update(tx_id: str, changes: dict[str, str]) -> Transaction`, `TransactionService.delete(tx_id: str) -> None`

구현 결정: update는 옵션 방식. `-id` 필수, `-date -type -category -amount -memo -tags` 중 하나 이상. 각 값은 Task 2 검증 함수 사용, `dataclasses.replace`. `-memo ""`, `-tags ""`는 비우기. 검증이 모두 통과한 뒤 한 번만 저장. 없는 id는 `AppError("없는 데이터입니다: id=…", "list 명령으로 id를 확인하세요.")`.

**Tests:**
```python
# update -amount 20000 → "[수정 완료] id=TX-000001", 다른 필드 불변
# update -date 를 과거로 → list 순서 갱신
# 유효 -amount + 잘못된 -date → 1, 아무것도 바뀌지 않음
# 변경 필드 없음 → 1 / 없는 id update·delete → 1, "없는 데이터"
# delete -id → "[삭제 완료] id=TX-000001", 다음 add는 TX-000002 이상
```

- [ ] Test  - [ ] Fail  - [ ] Code  - [ ] Pass  - [ ] Commit `feat: update and delete`

### Task 10: budget, summary (F4, F5)

**Files:** Create `tests/test_summary.py`; Modify `models.py`, `services.py`, `cli.py`

**Interfaces — Produces:**
- `@dataclass(frozen=True) Summary(month: str, count: int, income: int, expense: int, top: list[tuple[str, int]], budget: int | None)` — 속성 `balance: int`, `usage: float | None`(`round(expense / budget * 100, 1)`), `over: int`(`max(0, expense - budget)`)
- `BudgetService(repo: TransactionRepository, budgets: BudgetStore)`: `set_budget(month: str, amount: int) -> None`, `summarize(month: str, top: int = 3) -> Summary`

구현 결정: `iter_newest()`를 한 번 순회하며 누적(해당 월보다 과거가 나오면 중단). TOP N은 금액 내림차순, 같으면 이름순. 출력은 미션 예시 형식(`총 수입: …원` … `지출 TOP 3` / `1) rent 150000원`). 거래가 없는 달은 "데이터 없음"을 출력하고 예산이 있으면 예산 줄도 출력. 초과 시 `[경고] 예산을 N원 초과했습니다.` `budget set`은 `-month -amount` 필수, `budget list`는 설정된 예산 목록.

**Tests:**
```python
# 미션 예시: 수입 3000000, rent 150000, food 45000, transport 20000, 예산 500000
#   → 지출 215000, 잔액 2785000, "사용률 43.0%", 경고 없음, TOP 순서 rent/food/transport
# -top 1 → 1줄 / 지출 == 예산 → 100.0%, 경고 없음 / 1원 초과 → 경고
# 다른 달 거래 미포함 / 빈 달 → "데이터 없음", 코드 0
# budget set 금액 0, 월 2024-13 → 1 / 재실행해도 예산 유지
```

- [ ] Test  - [ ] Fail  - [ ] Code  - [ ] Pass  - [ ] Commit `feat: budget and summary`

### Task 11: import, export (F9)

**Files:** Create `csv_io.py`, `tests/test_csv.py`; Modify `cli.py`

**Interfaces — Produces:**
- `CSV_COLUMNS = ("date", "type", "category", "amount", "memo", "tags")`
- `export_csv(path: Path, rows: Iterable[Transaction]) -> int`
- `@dataclass ImportResult(imported: int, skipped: int, errors: list[str])`
- `import_csv(path: Path, repo: TransactionRepository, categories: CategoryStore) -> ImportResult`

구현 결정:
- export는 `-out` 필수, `-month`/`-from`/`-to` 중 하나 이상(함께 주면 AND). `SearchFilter` 재사용, `atomic_writer`, UTF-8, 최신순. 대상이 데이터 폴더 안의 `.jsonl`/`meta.json`이면 거부.
- import는 `utf-8-sig`, `newline=""`. 필수 헤더 `date,type,category,amount`가 없으면 전체 거부. 행 오류(검증 실패, 미등록 카테고리)는 건너뛰고 `행 N: 이유` 수집. 파일을 끝까지 읽은 뒤 `reserve_ids` + `add_many` **한 번**으로 저장.
- 출력: `[완료] export.csv (12 records)`, `[완료] imported=5, skipped=0`.

**Tests:**
```python
# 왕복: export 후 빈 data_dir에 import → id를 뺀 필드 동일 (쉼표·따옴표·줄바꿈 memo, 태그 2개)
# 조건 없는 export → 1, 파일 생성 안 됨
# 5행 중 2행 오류 → imported=3, skipped=2, 행 번호 출력
# 헤더에 amount 없음 → 1, 0건 / 없는 파일 → 1 / BOM 파일 → 성공
# cp949 파일 → 1, 0건 저장
# -out <data_dir>/transactions.jsonl → 1, 원본 불변
```

- [ ] Test  - [ ] Fail  - [ ] Code  - [ ] Pass  - [ ] Commit `feat: CSV import and export`

### Task 12: 백업 (B1)

**Files:** Create `backup.py`, `tests/test_backup.py`; Modify `cli.py`

**Interfaces — Produces:** `create_backup(data_dir: Path, now: datetime) -> Path`

구현 결정: `data/backups/YYYYMMDD-HHMMSS/`에 `*.jsonl`과 `meta.json` 복사(`shutil.copy2`). 같은 이름이 있으면 `-1`, `-2`를 붙인다. 출력 `[완료] 백업: <경로>`.

**Tests:** 고정 `now`로 폴더명 확인, 파일 내용 일치, 같은 `now`로 두 번 호출하면 두 폴더.

- [ ] Test  - [ ] Fail  - [ ] Code  - [ ] Pass  - [ ] Commit `feat: backup`

### Task 13: 반복 내역 (B2)

**Files:** Create `recurring.py`, `tests/test_recurring.py`; Modify `models.py`, `services.py`, `repository.py`(`init_data_dir`는 그대로, 파일은 첫 저장 때 생성), `cli.py`

**Interfaces — Produces:**
- `@dataclass(frozen=True) RecurringRule(id: str, type: TxType, day: int, amount: int, category: str, memo: str = "", tags: tuple[str, ...] = (), applied: tuple[str, ...] = ())`
- `RecurringStore(data_dir)`: `list_all() -> list[RecurringRule]`, `add(...) -> RecurringRule`, `remove(rule_id: str) -> bool`, `save_all(rules) -> None`
- `apply_month(month: str, store: RecurringStore, service: TransactionService) -> tuple[int, int]`(생성, 건너뜀)

구현 결정: `recurring add`는 대화형(타입, 매월 며칠(1-31), 금액, 카테고리, 메모, 태그), id는 `RC-0001`. `remove`는 `-id`, `apply`는 `-month`. 일자는 `min(day, calendar.monthrange(y, m)[1])`. `applied`에 있는 달은 건너뛴다. `TransactionService`는 선택 인자 `recurring: RecurringStore | None`을 받아, 카테고리 삭제의 사용 여부 확인과 `-replace`에 규칙도 포함한다.

**Tests:**
```python
# day 31, 2024-02 적용 → 2024-02-29 거래 1건
# 같은 달 두 번 → 두 번째 생성 0, 건너뜀 1
# 규칙만 쓰는 카테고리 remove → 1 / -replace → 규칙 카테고리도 변경
# 없는 규칙 remove → 1 / day 0, 32 → 재입력
```

- [ ] Test  - [ ] Fail  - [ ] Code  - [ ] Pass  - [ ] Commit `feat: recurring transactions`

### Task 14: 문서와 최종 검증 (R1, G1~G5, M1, L1, P1)

**Files:** Modify `README.md`; Create `docs/concepts.md`

- [ ] **README:** 실행 방법(Python 3.10+, `python -m budget_app <command> [options]`), 저장 파일 위치·형식(파일별 JSON 예시), 모든 명령 예시, **update는 옵션 방식으로 고정**, 종료 코드, import/export CSV 스키마 표(column/required/설명, UTF-8, 헤더 포함), 테스트 실행법.
- [ ] **concepts.md:** 다섯 절 — 파일 기반 CRUD·검색·요약·입출력 / 계층별 책임 / yield 스트리밍(이유, 역방향 읽기 동작) / 데코레이터 분리 / 타입 힌트 이점. 각 절은 실제 코드의 파일과 함수를 인용한다.
- [ ] **예시 실행:** 임시 `-data-dir`로 README의 명령을 모두 실행해 출력이 문서와 같은지 확인.
- [ ] **전체 테스트:** `python -m unittest discover -s tests -t . -v` → `OK`
- [ ] **3.10 확인:** `py -0`에 3.10이 있으면 `py -3.10 -m unittest discover -s tests -t .`. 없으면 확인하지 못했다고 보고한다.
- [ ] **외부 의존 확인:** `budget_app`의 import가 표준 라이브러리와 자체 모듈뿐인지 확인.
- [ ] **누락 대조:** [docs/plan.md](../../plan.md) 5장의 ID를 하나씩 실제 동작으로 확인.
- [ ] Commit `docs: README and concept notes`

## 요구 ID ↔ Task

| ID | Task | ID | Task |
|---|---|---|---|
| F1, F2 | 7 | S1, S6 | 3 |
| F3 | 8 | S2~S5 | 4 |
| F4, F5 | 10 | X1~X3 | 5 |
| F6, F6a | 6 | D1~D3, V1 | 2 (입력 흐름은 7) |
| F7, F8 | 9 | C1~C3 | 1 |
| F9 | 11 | M1, L1, P1, R1, G1~G5 | 14 |
| B1 | 12 | B2 | 13 |
| B3 | 7 | B4 | 3 |
