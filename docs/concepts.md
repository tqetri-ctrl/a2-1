# 설계 설명

## 1. 파일 기반 저장으로 CRUD·검색·요약·입출력 구현

거래 한 건은 `Transaction` dataclass(`models.py`)이고, 파일에는 JSON 한 줄로 저장합니다.

| 동작 | 방법 | 코드 |
|---|---|---|
| 생성 | 번호를 `meta.json`에 먼저 확정하고, 날짜 순서 위치에 병합 | `TransactionRepository.reserve_ids`, `add_many` |
| 조회 | 파일을 뒤에서부터 읽으면 최신순 | `iter_newest` |
| 수정 | 옛 항목을 뺀 흐름에 새 항목을 병합해 재작성 | `replace` |
| 삭제 | 해당 id를 뺀 흐름으로 재작성 | `delete` |
| 검색 | 최신순 흐름에 조건 필터 | `SearchFilter.matches`, `TransactionService.search` |
| 요약 | 전체를 한 번 순회하며 대상 월만 누적 (손으로 고친 파일의 순서가 어긋나도 합계가 맞음) | `BudgetService.summarize` |
| 입출력 | 검색 흐름을 CSV로 쓰기, 검증을 통과한 행을 한 번에 병합 | `csv_io.py` |

모든 쓰기는 `atomic_writer`(`storage.py`)를 거칩니다. 임시 파일에 쓰고 `flush`와 `fsync` 후 `os.replace`로 교체하므로, 도중에 실패하면 원본이 그대로 남습니다.

## 2. 계층별 책임

```
cli.py ──▶ services.py ──▶ repository.py ──▶ storage.py
  │            │                 │
  └────────────┴─────────────────┴──▶ models.py, validators.py, errors.py
```

- **모델** (`models.py`): 데이터의 모양. 파일이나 화면을 모릅니다.
- **저장소** (`repository.py`, `storage.py`): 파일 읽기·쓰기와 저장 순서. 업무 규칙을 모릅니다.
- **서비스** (`services.py`): "등록된 카테고리만 쓴다", "사용 중이면 삭제를 막는다" 같은 규칙.
- **CLI** (`cli.py`): 옵션 해석, 질문과 출력.

저장 형식을 바꾸려면 저장소만, 화면을 바꾸려면 CLI와 `formatters.py`만 고치면 됩니다.

## 3. `yield` 스트리밍의 이유와 동작

거래가 수십만 건이어도 `list -limit 3`은 3건만 필요합니다. 전부 리스트로 읽으면 시간과 메모리가 파일 크기에 비례합니다.

`read_jsonl`(`storage.py`)은 `yield`로 한 행씩 넘깁니다. 호출해도 바로 읽지 않고, 다음 값을 요청할 때 한 줄을 읽고 다시 멈춥니다.

`read_jsonl_reverse`는 파일 끝에서 4096바이트씩 읽어 줄바꿈으로 나눕니다. 블록의 첫 조각은 앞 블록에 이어지는 줄일 수 있어 다음 차례로 넘기고, 완성된 줄만 UTF-8로 해석합니다. 그래서 한글이 블록 경계에 걸려도 깨지지 않습니다.

`TransactionService.recent`는 `islice(self.repo.iter_newest(), limit)`이므로 필요한 만큼만 읽고 멈춥니다. 저장할 때도 `heapq.merge`가 기존 흐름과 새 항목을 한 건씩 합칩니다.

대가: 최신순을 유지하려고 추가할 때마다 파일을 다시 씁니다(O(n)). 또 거래 외의 작은 파일(카테고리, 예산, 반복 규칙)은 통째로 읽습니다.

## 4. 데코레이터로 공통 관심사 분리

모든 명령에 오류 처리, 로그, 시간 측정이 필요합니다. 함수마다 `try`를 쓰면 반복되고 빠뜨리기 쉬워서 `decorators.py`에 모았습니다.

`cli.py`의 `command()`가 모든 핸들러에 같은 순서로 적용합니다.

```python
HANDLERS[name] = handle_errors(log_call(measure_time(function)))
```

- `measure_time`: 실행 시간을 `app.log`에 기록
- `log_call`: 시작, 종료 코드, 실패한 예외 종류를 기록
- `handle_errors`: 가장 바깥에서 예외를 `[오류]`/`[힌트]`와 종료 코드 1로 변환

`functools.wraps`로 원래 함수 이름을 보존해 로그에 어떤 명령인지 남습니다. 새 명령은 `@command("이름")`만 붙이면 같은 동작을 얻습니다.

## 5. 타입 힌트의 이점

**값의 범위를 드러냅니다.** `TxType = Literal["income", "expense"]`이므로 `parse_type`을 거친 값만 `Transaction.type`에 넣어야 한다는 계약이 보입니다. `"expence"` 같은 오타는 편집기와 타입 검사기가 찾을 수 있습니다.

**"없을 수 있음"을 알립니다.** `get(self, tx_id: str) -> Transaction | None`을 보면 호출하는 쪽이 `None`을 처리해야 합니다. `TransactionService.update`는 이 경우 "없는 데이터" 오류를 냅니다.

**한 번에 오는지, 하나씩 오는지 구분합니다.** `iter_newest() -> Iterator[Transaction]`은 한 번만 순회할 수 있고, `CategoryStore.list_all() -> list[str]`은 여러 번 쓸 수 있습니다.

**데코레이터를 거쳐도 서명이 유지됩니다.** `ParamSpec`을 쓴 `Callable[P, int] -> Callable[P, int]` 덕분에 감싼 함수의 인자를 계속 검사할 수 있습니다.

파이썬은 타입 힌트를 실행 중에 강제하지 않습니다. 그래서 파일과 사용자 입력은 `validators.py`와 `from_dict`에서 따로 검증합니다.
