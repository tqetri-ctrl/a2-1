# a2-1: 용돈 기입장 (budget_app)

파일에 저장하는 콘솔 가계부입니다. 구조와 설계 이유는 [docs/concepts.md](docs/concepts.md)에 정리했습니다.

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
