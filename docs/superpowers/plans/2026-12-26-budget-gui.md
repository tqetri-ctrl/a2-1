# budget_app GUI Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 콘솔 `budget_app`의 모든 기능을 마우스와 키보드로 쓰는 tkinter 한 화면 대시보드를 만든다.

**Architecture:** 위젯 없이 동작하는 `Controller`가 기존 서비스·저장소를 호출하고, 위젯 모듈은 표시와 입력만 맡는다. 콘솔과 GUI가 함께 쓰는 규칙은 `csv_io.py`, `validators.py`로 옮긴다.

**Tech Stack:** Python 3.10+, tkinter/ttk (Tk 8.6), 표준 라이브러리만, unittest.

**Spec:** [2026-12-26-budget-gui-design.md](../specs/2026-12-26-budget-gui-design.md) — 화면 배치, 단축키 표, 팝업 표는 설계 문서를 그대로 따른다.

## Global Constraints

- 표준 라이브러리만. Python 3.10에서 없는 기능 사용 금지. 모든 함수에 타입 힌트.
- `budget_app/gui/`는 `budget_app.cli`를 가져오지 않는다. 검증·업무 규칙을 새로 만들지 않는다.
- 콘솔의 출력과 동작은 바뀌지 않는다. 기존 76개 테스트는 수정 없이 통과한다.
- 창 1100×700, 최소 960×600. 글꼴 `맑은 고딕`, 테마 `vista`(없으면 `clam`).
- 삭제 확인 창의 기본 버튼은 `아니오`. 성공에는 팝업을 띄우지 않는다.
- 화면에 스택트레이스를 출력하지 않는다. 상세 오류는 `app.log`에만.
- 제너레이터를 열린 채 보관하지 않는다 (Windows 파일 교체).
- 작업 브랜치 `2026-12-26-budget-gui`. `main`에 직접 커밋하지 않는다.
- 테스트: `python -m unittest discover -s tests -t . -v`

## Review Focus

1. 창이 열린 동안 데이터 파일이 손상됨 → 표를 비우고 파일·행 번호 팝업, 저장하지 않음 (Task 5).
2. 저장이 실패함(파일 잠김, `PermissionError`) → 폼의 값이 그대로 남음 (Task 6).
3. 입력칸에서 `Delete` → 글자만 지워지고 거래는 삭제되지 않음 (Task 7).
4. 폼에 불러온 거래를 콘솔에서 먼저 삭제함 → `없는 데이터` 안내, 값 유지 (Task 6).
5. 이모지·줄바꿈·아주 긴 메모가 있는 거래 → 표와 폼이 열리고, 메모를 고치지 않고 저장하면 내용이 보존됨 (Task 6).

## File Structure

| 파일 | 책임 |
|---|---|
| `budget_app/gui/__init__.py` | 패키지 |
| `budget_app/gui/controller.py` | 화면 상태와 동작 (위젯 없음) |
| `budget_app/gui/app.py` | 메인 창 조립, 단축키, 예외 처리, 상태 메시지 |
| `budget_app/gui/__main__.py` | `-data-dir`, DPI, 로그, 시작 |
| `budget_app/gui/dashboard.py` | `SummaryPanel`, `SearchPanel`, `TransactionTable` |
| `budget_app/gui/form.py` | `TransactionForm` |
| `budget_app/gui/dialogs.py` | 작은 창 |
| `tests/gui_helpers.py`, `tests/test_gui_*.py` | 테스트 |

각 Task는 **테스트 작성 → 실패 확인 → 구현 → 전체 통과 확인 → 커밋** 순서다.

---

### Task 1: 공용 규칙 옮기기

**Files:** Modify `budget_app/csv_io.py`, `budget_app/validators.py`, `budget_app/cli.py`; Test `tests/test_shared_rules.py`

**Interfaces — Produces:**
- `csv_io.export_range(month: str | None, date_from: str | None, date_to: str | None) -> tuple[str | None, str | None]` — 셋 다 `None`이면 `AppError("내보낼 기간 조건이 없습니다.", …)`, 시작 > 끝이면 `AppError("시작일이 종료일보다 늦습니다.", …)`, 값은 `parse_month`/`parse_date`로 검증
- `csv_io.check_export_target(path: Path, data_dir: Path) -> None` — 데이터 폴더 안의 `.jsonl`, `meta.json`이면 `AppError`
- `validators.parse_day(text: str) -> int` — 1~31

`cli.py`의 `_parse_day`와 export의 기간 계산·대상 검사를 이 함수들로 바꾼다. 힌트 문구는 옵션 이름이 없는 표현으로 바꾸지 말고 지금 콘솔 문구를 유지한다.

```python
assert export_range("2024-01", None, None) == ("2024-01-01", "2024-01-31")
assert export_range("2024-01", "2024-01-10", None) == ("2024-01-10", "2024-01-31")
# (None, None, None) → AppError, ("2024-02" , None, "2024-01-01") 은 빈 범위 그대로 허용(현재 동작)
# check_export_target(data/"Transactions.JSONL", data) → AppError, data/"a.csv" → 통과
# parse_day("0"), ("32"), ("x") → AppError, parse_day("31") == 31
```

- [ ] Test  - [ ] Fail  - [ ] Code  - [ ] Pass  - [ ] Commit `refactor: share export and day rules`

### Task 2: Controller

**Files:** Create `gui/__init__.py`, `gui/controller.py`; Test `tests/test_gui_controller.py`

**Interfaces — Produces:**
- `@dataclass(frozen=True) FormValues(date: str, type: str, category: str, amount: str, memo: str = "", tags: str = "")`
- `class FormError(Exception)`: `errors: dict[str, AppError]` (키는 필드 이름)
- `@dataclass(frozen=True) Page(rows: list[Transaction], has_more: bool)`
- `normalize_amount(text: str) -> str` — `^\d{1,3}(,\d{3})+$`일 때만 쉼표 제거, 그 외에는 원문
- `class Controller(data_dir: Path, today: date)`:
  - 속성 `data_dir`, `today`, `month: str`, `limit: int`(200), `condition: SearchFilter`, `is_searching: bool`
  - `shift_month(delta: int) -> None`, `set_month(text: str) -> None`, `this_month() -> None`
  - `set_search(date_from: str, date_to: str, type: str, category: str, query: str, tag: str) -> None` (빈 문자열 = 조건 없음), `clear_search() -> None`, `more() -> None`(+200)
  - `page() -> Page`, `summary() -> Summary`, `categories() -> list[str]`, `get(tx_id: str) -> Transaction | None`
  - `save(tx_id: str | None, values: FormValues) -> Transaction`, `delete(tx_id: str) -> None`

구현 결정: `page`는 `islice(service.search(f), limit + 1)`을 리스트로 만든다. 달 보기의 `f`는 `SearchFilter(date_from=f"{month}-01", date_to=f"{month}-31")`. 달을 바꾸거나 검색을 바꾸면 `limit`은 200으로 되돌린다. `save`는 모든 필드를 검증해 오류를 모은 뒤 `FormError`, 통과하면 `tx_id`가 `None`일 때 `service.add`, 아니면 `service.update`.

```python
# today 2024-01-20 → month "2024-01"; shift_month(-1) → "2023-12"; "2024-12" +1 → "2025-01"
# set_month("2024-13") → AppError, month 불변
# 201건 → page(): 200행, has_more True; more() → 201행, False
# 검색 조건이 있으면 다른 달 거래도 포함, clear_search() → 달 보기
# set_search 의 from > to → AppError, 이전 조건 유지
# normalize_amount("15,000") == "15000"; "1,5" 는 그대로 → save 시 amount 오류
# 날짜·금액이 모두 틀림 → FormError.errors 키 {"date","amount"}, 파일 변화 없음
# save(None, …) 후 page()에 나타남; save(id, …) 수정; delete 없는 id → AppError
# page() 직후 save가 성공한다 (열린 파일 없음)
```

- [ ] Test  - [ ] Fail  - [ ] Code  - [ ] Pass  - [ ] Commit `feat: GUI controller`

### Task 3: 창 골격과 오류 처리

**Files:** Create `gui/app.py`, `gui/__main__.py`, `tests/gui_helpers.py`; Test `tests/test_gui_app.py`

**Interfaces — Produces:**
- `class App(root: tk.Tk, controller: Controller)`: `refresh() -> None`, `set_status(text: str) -> None`, `show_error(exc_type, exc, tb) -> None`, `close() -> None`; 속성 `root`, `controller`, `status: tk.StringVar`, 프레임 `top`, `left`, `right`, `bottom`
- `main(argv: list[str] | None = None) -> int`
- `tests.gui_helpers.GuiCase(TempDirCase)`: `setUp`에서 `tk.Tk()`를 만들어 `withdraw`, `TclError`면 `skipTest`; `self.app`, `self.controller`(today 2024-01-20); 정리 때 `destroy`. `messagebox`를 patch해 `self.shown`에 (종류, 문구)를 기록한다.

구현 결정: `root.report_callback_exception = self.show_error`. `AppError`는 `cause + "\n\n" + hint` 팝업, 그 밖의 예외는 `logger.error(..., exc_info=...)` 후 `예상하지 못한 오류가 발생했습니다. app.log를 확인하세요.`. `__main__`은 `init_data_dir` → `setup_logging` → DPI(`ctypes.windll.shcore.SetProcessDpiAwareness(1)`, 실패는 무시) → 창; 시작 오류는 팝업 후 1 반환, `finally: close_logging()`. 창 제목 `용돈 기입장 - <data_dir 절대 경로>`.

```python
# show_error(AppError) → 팝업에 원인과 힌트; RuntimeError → "app.log" 문구, stderr 에 Traceback 없음
# main(["-data-dir", <파일 경로>]) → 1, showerror 호출, Traceback 없음
# root.title()에 data_dir 포함, minsize == (960, 600)
```

- [ ] Test  - [ ] Fail  - [ ] Code  - [ ] Pass  - [ ] Commit `feat: GUI window and error handling`

### Task 4: 요약 영역

**Files:** Create `gui/dashboard.py`; Modify `gui/app.py`; Test `tests/test_gui_summary.py`

**Interfaces — Produces:** `class SummaryPanel(parent, app: App)`: `refresh() -> None`, 위젯 속성 `month_var`, `month_entry`, `totals_var`, `budget_var`, `bar: ttk.Progressbar`, `top_var`

문구: `수입 3,000,000  지출 215,000  잔액 2,785,000`, `43.0% (500,000원)`, `예산을 N원 초과했습니다`, `예산 없음`, `지출 TOP 3:  rent 150,000 · …`, 거래 없는 달 `데이터 없음`. 막대 값은 `min(usage, 100)`, 초과 시 빨간 스타일. `◀ ▶`와 `[이번 달]` 버튼, `month_entry`의 `Enter`는 `set_month`. `[예산 설정]` 버튼은 Task 8에서 연결한다.

```python
# 미션 예시 데이터 → totals_var, budget_var 에 "43.0%", bar["value"] == 43
# 예산 100000 → bar 100, "초과" 문구
# ◀ 버튼 invoke → month_var "2023-12", top_var "데이터 없음", 수입 0
# month_entry 에 "bad" 후 Enter → AppError 팝업, 달 불변
```

- [ ] Test  - [ ] Fail  - [ ] Code  - [ ] Pass  - [ ] Commit `feat: GUI summary`

### Task 5: 검색과 거래 표

**Files:** Modify `gui/dashboard.py`, `gui/app.py`; Test `tests/test_gui_table.py`

**Interfaces — Produces:**
- `class SearchPanel(parent, app)`: `vars: dict[str, tk.StringVar]`(키 `date_from date_to type category query tag`), `search() -> None`, `reset() -> None`, `first_entry`
- `class TransactionTable(parent, app)`: `tree: ttk.Treeview`(열 `date type category amount memo tags`, 항목 iid = 거래 id), `count_var`, `more_button`, `refresh() -> None`, `selected_id() -> str | None`

표시: 타입 `지출`/`수입`(태그로 글자색 구분), 금액 `3,000,000` 오른쪽 정렬, 메모 줄바꿈 → 공백, 콤보 `전체`는 조건 없음. 아래 문구 `N건 표시 · 2024-01` 또는 `N건 표시 · 전체 기간`, 더 있으면 `N건+`. `refresh`는 선택돼 있던 id가 있으면 다시 선택한다. 읽기에서 `AppError`가 나면 표를 비우고 오류를 올린다.

```python
# 달 보기 최신순, amount 셀 "45,000"; 검색 type=수입 → 전체 기간 결과와 "전체 기간" 문구
# 201건 → "200건+", more_button invoke → "201건"
# [Review 1] transactions.jsonl 에 "{broken" 추가 후 app.refresh() → 표 0행, 팝업에 "행", 파일 내용 불변
```

- [ ] Test  - [ ] Fail  - [ ] Code  - [ ] Pass  - [ ] Commit `feat: GUI search and table`

### Task 6: 입력 폼

**Files:** Create `gui/form.py`; Modify `gui/app.py`, `gui/dashboard.py`; Test `tests/test_gui_form.py`

**Interfaces — Produces:** `class TransactionForm(parent, app)`:
`vars`(키 `date type category amount memo tags`), `errors: dict[str, tk.StringVar]`, `entries: dict[str, ttk.Widget]`, `tx_id: str | None`, `title_var`, `delete_button`, `new() -> None`, `load(tx: Transaction) -> None`, `copy_from(tx) -> None`, `save() -> None`, `delete() -> None`, `is_dirty() -> bool`, `confirm_discard() -> bool`, `refresh_categories() -> None`

구현 결정: 상태·저장 후 유지 항목·오류 표시는 설계 3절 ④ 그대로. `is_dirty`는 불러온 직후 값과 비교. 표 선택 이벤트에서 선택 id가 `tx_id`와 같으면 무시하고, 버리기를 거절하면 이전 선택을 되돌린다. 더블클릭은 금액 칸에 포커스. `refresh`는 폼 값을 건드리지 않는다. 저장 중에는 대기 커서. 저장 문구 `저장 완료: TX-000001`, 보는 범위 밖이면 `저장 완료: TX-000001 (2023-12-01, 현재 화면 밖)`. 삭제 확인 문구에 날짜·카테고리·금액을 넣는다.

```python
# new(): 날짜 2024-01-20, 타입 expense, delete_button disabled
# 저장 후: 날짜·타입·카테고리 유지, 금액·메모·태그 비움, status "저장 완료: TX-000001"
# 행 load → 제목 "수정: TX-000001"; 금액 바꿔 저장 → 반영
# 잘못된 금액 → errors["amount"] 에 원인, 값 유지
# 삭제 확인 "아니오" → 남음, "예" → 삭제, "삭제 완료"
# 값 변경 후 다른 행 선택 + 버리기 "아니오" → 폼 값과 선택 유지
# [Review 2] repository 의 atomic_writer 가 PermissionError → 팝업, 폼 값 유지
# [Review 4] load 후 repo.delete → save() → "없는 데이터" 팝업, 값 유지
# [Review 5] 메모 "🍜 줄1\n줄2" + 500자: 표·폼 표시, 금액만 고쳐 저장 → 메모 동일
```

- [ ] Test  - [ ] Fail  - [ ] Code  - [ ] Pass  - [ ] Commit `feat: GUI transaction form`

### Task 7: 단축키, 우클릭, 닫기

**Files:** Modify `gui/app.py`, `gui/dashboard.py`; Test `tests/test_gui_keys.py`

**Interfaces — Produces:** `App.shortcuts: dict[str, Callable[[], None]]`(Tk 이벤트 이름 → 동작), `TransactionTable.menu: tk.Menu`

설계 4절 표를 따른다. `<Delete>`는 `shortcuts`에 넣지 않고 `tree`에만 바인딩한다. `Enter`는 폼 칸에서 저장, 검색 칸에서 검색, `month_entry`에서 달 이동. `<Escape>`는 `form.new()`(변경이 있으면 확인). `WM_DELETE_WINDOW` → `close()`가 `confirm_discard` 후 `destroy`. 우클릭 메뉴 `수정 / 삭제 / 같은 내용으로 새로 입력`은 클릭한 행을 먼저 선택한다.

```python
# shortcuts 키: <Control-n> <Control-s> <Control-f> <Escape> <Alt-Left> <Alt-Right> <F5>
# 각 항목 호출 시 해당 동작 (새 폼 / 저장 / 달 이동 / 파일 다시 읽기)
# [Review 3] tree.bind("<Delete>") 있음, root·entry 에는 거래 삭제 바인딩 없음
# 메뉴 "같은 내용으로 새로 입력" → tx_id None, 날짜는 오늘, 나머지 복사
# 변경이 있는 상태에서 close() + "아니오" → 창 유지
```

- [ ] Test  - [ ] Fail  - [ ] Code  - [ ] Pass  - [ ] Commit `feat: GUI shortcuts and context menu`

### Task 8: 카테고리와 예산 창

**Files:** Create `gui/dialogs.py`; Modify `gui/controller.py`, `gui/app.py`, `gui/dashboard.py`, `gui/form.py`; Test `tests/test_gui_dialogs.py`

**Interfaces — Produces:**
- `Controller.add_category(name: str) -> None`, `category_usage(name: str) -> tuple[int, int]`(거래 수, 반복 규칙 수), `remove_category(name: str, replace: str | None = None) -> int`, `set_budget(amount_text: str) -> None`(선택한 달, `normalize_amount` + `parse_amount`), `budgets() -> list[Budget]`
- `class Dialog(tk.Toplevel)`: 모달(`transient`, `grab_set`), `<Escape>`로 닫기; `CategoryDialog(app)`(`listbox`, `name_var`, `replace_var`, `add()`, `remove()`), `BudgetDialog(app)`(`amount_var`, `save()`, `tree`)

카테고리가 사용 중이면 `replace_var` 콤보를 보여 주고, 선택 후 확인 `N건을 <대상>(으)로 옮기고 삭제할까요?`. 사용 중이 아니어도 삭제 확인을 거친다. 창을 닫거나 바꾼 뒤에는 `app.refresh()`와 `form.refresh_categories()`. 폼의 `[+]`는 `CategoryDialog`를 연다.

```python
# add("pet") → 목록·폼 콤보에 반영; 중복·빈 이름 → 팝업
# 사용 중 remove, 대상 없음 → 그대로; 대상 etc + "예" → 거래 category etc
# 반복 규칙만 사용하는 카테고리도 대상 선택 요구
# BudgetDialog 에 "500,000" 저장 → 요약 영역 갱신; "0" → 팝업
```

- [ ] Test  - [ ] Fail  - [ ] Code  - [ ] Pass  - [ ] Commit `feat: GUI category and budget dialogs`

### Task 9: 반복 내역 창

**Files:** Modify `gui/dialogs.py`, `gui/controller.py`, `gui/app.py`; Test `tests/test_gui_recurring.py`

**Interfaces — Produces:**
- `Controller.rules() -> list[RecurringRule]`, `add_rule(day: str, values: FormValues) -> RecurringRule`(`values.date`는 쓰지 않음; 오류는 `FormError`, 키 `day` 포함), `remove_rule(rule_id: str) -> None`, `apply_rules() -> tuple[int, int]`(선택한 달)
- `RecurringDialog(app)`: `tree`, `vars`(키 `type day amount category memo tags`), `add()`, `remove()`, `apply()`

결과 문구 `생성 N건, 건너뜀 M건`(상태 메시지). 삭제는 확인 후.

```python
# add_rule("31", …) → 목록에 RC-0001; month 2024-02 apply → (1, 0), 다시 → (0, 1)
# day "32" → 창의 오류 표시, 규칙 없음
# remove 확인 "아니오" → 남음
```

- [ ] Test  - [ ] Fail  - [ ] Code  - [ ] Pass  - [ ] Commit `feat: GUI recurring dialog`

### Task 10: 가져오기, 내보내기, 백업

**Files:** Modify `gui/dialogs.py`, `gui/controller.py`, `gui/app.py`; Test `tests/test_gui_files.py`

**Interfaces — Produces:**
- `Controller.import_file(path: Path) -> ImportResult`, `export_file(path: Path, month: str | None, date_from: str | None, date_to: str | None) -> int`(`export_range` + `check_export_target` + `export_csv`; `export_range`의 `AppError`는 옵션 이름이 없는 힌트 `시작일과 종료일을 확인하세요.`로 바꿔 올림), `backup() -> Path`
- `dialogs.import_csv_dialog(app)`, `ExportDialog(app)`(`mode_var`: `month`/`range`, `from_var`, `to_var`, `export()`), `dialogs.backup_now(app)`

파일 선택은 `filedialog.askopenfilename` / `asksaveasfilename(defaultextension=".csv")`; 취소(빈 문자열)는 아무것도 하지 않는다. 가져오기 결과 창은 `imported=N, skipped=M`과 이유 목록(스크롤). 내보내기 `export.csv (N records)`, 백업 `백업: <경로>`는 상태 메시지.

```python
# export month → 파일 생성, 건수; range 두 칸 모두 빈 값 → 팝업
# 저장 창에서 data/transactions.jsonl 선택 → 팝업, 원본 불변
# import: 2행 중 1행 오류 → imported=1, skipped=1, 결과 창에 "3행"; 표 갱신
# 선택 취소 → 변화 없음; backup → 폴더 생성, 상태 메시지
```

- [ ] Test  - [ ] Fail  - [ ] Code  - [ ] Pass  - [ ] Commit `feat: GUI import, export and backup`

### Task 11: 문서와 실제 화면 확인

**Files:** Modify `README.md`

- [ ] README `실행 방법`에 `python -m budget_app.gui [-data-dir <폴더>]`, 단축키 표, 화면 이미지 추가.
- [ ] 임시 데이터 폴더로 실제 창을 띄워 마우스만으로, 키보드만으로 각각 추가·검색·수정·삭제. 창을 캡처해 `docs/images/09-gui.png`에 저장. 조작·캡처 권한을 받지 못하면 확인하지 못했다고 보고한다.
- [ ] 150% 배율 확인. 배율을 바꿔야 하면 사용자에게 요청한다.
- [ ] 전체 테스트 `OK`, `budget_app`의 import가 표준 라이브러리와 자체 모듈뿐인지 확인.
- [ ] Commit `docs: GUI usage`

## 설계 ↔ Task

| 설계 절 | Task |
|---|---|
| 3 ① / ② ③ / ④ / ⑤ | 4 / 5 / 6 / 3, 6 |
| 4 키보드·마우스 | 5, 6, 7 |
| 5 작은 창 | 8, 9, 10 |
| 6 오류·안전 | 2, 3, 5, 6 |
| 7 구조 | 1, 2, 3 |
| 8 검증 | 각 Task, 11 |
