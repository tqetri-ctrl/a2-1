"""명령 파싱과 화면 입출력."""
import argparse
import sys
from collections.abc import Callable, Iterable
from datetime import datetime
from pathlib import Path
from typing import Any, NoReturn, TypeVar

from budget_app.backup import create_backup
from budget_app.csv_io import export_csv, import_csv
from budget_app.decorators import (close_logging, handle_errors, log_call, measure_time,
                                   report, setup_logging)
from budget_app.errors import AppError
from budget_app.formatters import format_row
from budget_app.models import SearchFilter, Transaction
from budget_app.recurring import RecurringStore, apply_month
from budget_app.repository import (BudgetStore, CategoryStore, TransactionRepository,
                                   init_data_dir)
from budget_app.services import BudgetService, TransactionService
from budget_app.validators import (parse_amount, parse_date, parse_month, parse_name, parse_positive_int,
                                   parse_tags, parse_type)

T = TypeVar("T")
Handler = Callable[[argparse.Namespace], int]
HANDLERS: dict[str, Handler] = {}


def command(name: str) -> Callable[[Handler], Handler]:
    """핸들러에 공통 데코레이터를 적용하고 명령 이름에 등록한다."""

    def register(function: Handler) -> Handler:
        HANDLERS[name] = handle_errors(log_call(measure_time(function)))
        return function

    return register


class BudgetParser(argparse.ArgumentParser):
    """-help를 지원하고 사용법 오류를 원인 + 힌트로 출력하는 파서."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        kwargs["add_help"] = False
        kwargs["allow_abbrev"] = False
        super().__init__(*args, **kwargs)
        self.add_argument("-h", "-help", "--help", action="help", help="사용 방법 출력")

    def error(self, message: str) -> NoReturn:
        print(f"[오류] 명령 사용법이 올바르지 않습니다: {message}", file=sys.stderr)
        print(f"[힌트] {self.prog} -help", file=sys.stderr)
        raise SystemExit(2)


def _option(parser: argparse.ArgumentParser, name: str, help: str, **kwargs: Any) -> None:
    parser.add_argument(f"-{name}", f"--{name}", help=help, **kwargs)


def _data_dir(parser: argparse.ArgumentParser) -> None:
    _option(parser, "data-dir", "데이터 폴더 (기본 ./data)", default=argparse.SUPPRESS)


def build_parser() -> argparse.ArgumentParser:
    parser = BudgetParser(prog="python -m budget_app", description="콘솔 가계부")
    _data_dir(parser)
    commands = parser.add_subparsers(dest="command", metavar="<command>", required=True)

    def add(group: Any, name: str, help: str) -> argparse.ArgumentParser:
        sub = group.add_parser(name, help=help, description=help)
        _data_dir(sub)
        return sub

    def nested(name: str, help: str) -> Any:
        return add(commands, name, help).add_subparsers(dest="action", metavar="<action>", required=True)

    add(commands, "add", "거래 추가 (대화형)")

    sub = add(commands, "list", "거래 목록 (최신순)")
    _option(sub, "limit", "출력 건수 (기본 10)", default="10")

    sub = add(commands, "search", "거래 검색")
    _option(sub, "from", "시작일 YYYY-MM-DD", dest="date_from")
    _option(sub, "to", "종료일 YYYY-MM-DD", dest="date_to")
    _option(sub, "category", "카테고리")
    _option(sub, "type", "income / expense")
    _option(sub, "q", "메모 키워드", dest="query")
    _option(sub, "tag", "태그")

    sub = add(commands, "summary", "월별 요약")
    _option(sub, "month", "YYYY-MM", required=True)
    _option(sub, "top", "지출 카테고리 순위 수 (기본 3)", default="3")

    sub = add(commands, "update", "거래 수정 (옵션 방식)")
    _option(sub, "id", "거래 id", required=True)
    for name in ("date", "type", "category", "amount", "memo", "tags"):
        _option(sub, name, f"새 {name}")

    sub = add(commands, "delete", "거래 삭제")
    _option(sub, "id", "거래 id", required=True)

    sub = add(commands, "import", "CSV 가져오기")
    _option(sub, "from", "가져올 CSV 파일", dest="source", required=True)

    sub = add(commands, "export", "CSV 내보내기 (-month 또는 -from/-to 필수)")
    _option(sub, "out", "저장할 CSV 파일", required=True)
    _option(sub, "month", "YYYY-MM")
    _option(sub, "from", "시작일 YYYY-MM-DD", dest="date_from")
    _option(sub, "to", "종료일 YYYY-MM-DD", dest="date_to")

    add(commands, "backup", "데이터 백업")

    group = nested("category", "카테고리 관리")
    add(group, "add", "카테고리 추가")
    add(group, "list", "카테고리 목록")
    sub = add(group, "remove", "카테고리 삭제")
    _option(sub, "replace", "사용 중일 때 옮길 카테고리")

    group = nested("budget", "예산 설정/조회")
    sub = add(group, "set", "월 예산 설정")
    _option(sub, "month", "YYYY-MM", required=True)
    _option(sub, "amount", "예산 금액", required=True)
    add(group, "list", "설정한 예산 목록")

    group = nested("recurring", "반복 내역")
    add(group, "add", "반복 규칙 추가 (대화형)")
    add(group, "list", "반복 규칙 목록")
    sub = add(group, "remove", "반복 규칙 삭제")
    _option(sub, "id", "규칙 id", required=True)
    sub = add(group, "apply", "해당 월에 반복 내역 생성")
    _option(sub, "month", "YYYY-MM", required=True)
    return parser


def _service(args: argparse.Namespace) -> TransactionService:
    return TransactionService(TransactionRepository(args.data_dir), CategoryStore(args.data_dir),
                              RecurringStore(args.data_dir))


def prompt_until(label: str, parse: Callable[[str], T]) -> T:
    """올바른 값이 들어올 때까지 같은 항목을 다시 묻는다."""
    while True:
        try:
            return parse(input(label))
        except AppError as error:
            report(error.cause, error.hint)


def _print_rows(transactions: Iterable[Transaction]) -> None:
    empty = True
    for tx in transactions:
        empty = False
        print(format_row(tx))
    if empty:
        print("데이터 없음")


@command("add")
def add_transaction(args: argparse.Namespace) -> int:
    service = _service(args)
    tx = service.add(
        date=prompt_until("날짜(YYYY-MM-DD): ", parse_date),
        type=prompt_until("타입(income/expense): ", parse_type),
        category=prompt_until("카테고리: ", lambda text: service.require_category(text.strip())),
        amount=prompt_until("금액(양수): ", parse_amount),
        memo=input("메모(선택): ").strip(),
        tags=parse_tags(input("태그(쉼표로 구분, 없으면 엔터): ")),
    )
    print(f"[저장 완료] id={tx.id}")
    return 0


@command("list")
def list_transactions(args: argparse.Namespace) -> int:
    _print_rows(_service(args).recent(parse_positive_int(args.limit)))
    return 0


def _date_range(args: argparse.Namespace) -> tuple[str | None, str | None]:
    start = None if args.date_from is None else parse_date(args.date_from)
    end = None if args.date_to is None else parse_date(args.date_to)
    if start and end and start > end:
        raise AppError("시작일이 종료일보다 늦습니다.", "-from 에 더 이른 날짜를 지정하세요.")
    return start, end


@command("search")
def search_transactions(args: argparse.Namespace) -> int:
    start, end = _date_range(args)
    condition = SearchFilter(
        date_from=start, date_to=end, category=args.category,
        type=None if args.type is None else parse_type(args.type),
        query=args.query, tag=args.tag,
    )
    _print_rows(_service(args).search(condition))
    return 0


@command("update")
def update_transaction(args: argparse.Namespace) -> int:
    fields = ("date", "type", "category", "amount", "memo", "tags")
    changes = {name: getattr(args, name) for name in fields if getattr(args, name) is not None}
    tx = _service(args).update(args.id, changes)
    print(f"[수정 완료] id={tx.id}")
    return 0


@command("delete")
def delete_transaction(args: argparse.Namespace) -> int:
    _service(args).delete(args.id)
    print(f"[삭제 완료] id={args.id}")
    return 0


def _budgets(args: argparse.Namespace) -> BudgetService:
    return BudgetService(TransactionRepository(args.data_dir), BudgetStore(args.data_dir))


@command("budget set")
def budget_set(args: argparse.Namespace) -> int:
    month, amount = parse_month(args.month), parse_amount(args.amount)
    _budgets(args).set_budget(month, amount)
    print(f"[저장 완료] {month} 예산 {amount}원")
    return 0


@command("budget list")
def budget_list(args: argparse.Namespace) -> int:
    budgets = BudgetStore(args.data_dir).list_all()
    for budget in budgets:
        print(f"{budget.month}: {budget.amount}원")
    if not budgets:
        print("데이터 없음")
    return 0


@command("summary")
def show_summary(args: argparse.Namespace) -> int:
    summary = _budgets(args).summarize(parse_month(args.month), parse_positive_int(args.top))
    if summary.count:
        print(f"총 수입: {summary.income}원")
        print(f"총 지출: {summary.expense}원")
        print(f"잔액: {summary.balance}원")
    else:
        print("데이터 없음")
    if summary.budget is not None:
        print(f"예산: {summary.budget}원 (사용률 {summary.usage}%)")
    if summary.over:
        print(f"[경고] 예산을 {summary.over}원 초과했습니다.")
    if summary.top:
        print(f"\n지출 TOP {len(summary.top)}")
        for rank, (category, amount) in enumerate(summary.top, 1):
            print(f"{rank}) {category} {amount}원")
    return 0


@command("export")
def export_transactions(args: argparse.Namespace) -> int:
    if args.month is None and args.date_from is None and args.date_to is None:
        raise AppError("내보낼 기간 조건이 없습니다.", "-month YYYY-MM 또는 -from/-to 를 지정하세요.")
    start, end = _date_range(args)
    if args.month is not None:
        month = parse_month(args.month)
        start = max(filter(None, (start, f"{month}-01")))
        end = min(filter(None, (end, f"{month}-31")))
    path = Path(args.out)
    target, data_dir = path.resolve(), args.data_dir.resolve()
    if data_dir in target.parents and (target.suffix.lower() == ".jsonl"
                                       or target.name.lower() == "meta.json"):
        raise AppError("데이터 파일에는 내보낼 수 없습니다.", "-out 에 다른 파일 이름을 지정하세요.")
    count = export_csv(path, _service(args).search(SearchFilter(date_from=start, date_to=end)))
    print(f"[완료] {args.out} ({count} records)")
    return 0


@command("import")
def import_transactions(args: argparse.Namespace) -> int:
    result = import_csv(Path(args.source), TransactionRepository(args.data_dir),
                        CategoryStore(args.data_dir))
    for message in result.errors:
        print(f"[건너뜀] {message}", file=sys.stderr)
    print(f"[완료] imported={result.imported}, skipped={result.skipped}")
    return 0


@command("backup")
def backup_data(args: argparse.Namespace) -> int:
    print(f"[완료] 백업: {create_backup(args.data_dir, datetime.now())}")
    return 0


def _parse_day(text: str) -> int:
    if not text.strip().isdecimal() or not 1 <= int(text) <= 31:
        raise AppError("일자는 1~31이어야 합니다.", "예: 25")
    return int(text)


@command("recurring add")
def recurring_add(args: argparse.Namespace) -> int:
    service = _service(args)
    rule = RecurringStore(args.data_dir).add(
        type=prompt_until("타입(income/expense): ", parse_type),
        day=prompt_until("매월 며칠(1-31): ", _parse_day),
        amount=prompt_until("금액(양수): ", parse_amount),
        category=prompt_until("카테고리: ", lambda text: service.require_category(text.strip())),
        memo=input("메모(선택): ").strip(),
        tags=parse_tags(input("태그(쉼표로 구분, 없으면 엔터): ")),
    )
    print(f"[저장 완료] id={rule.id}")
    return 0


@command("recurring list")
def recurring_list(args: argparse.Namespace) -> int:
    rules = RecurringStore(args.data_dir).list_all()
    for rule in rules:
        print(f"{rule.id} | 매월 {rule.day}일 | {rule.type} | {rule.category} | "
              f"{rule.amount} | {rule.memo}".rstrip())
    if not rules:
        print("데이터 없음")
    return 0


@command("recurring remove")
def recurring_remove(args: argparse.Namespace) -> int:
    if not RecurringStore(args.data_dir).remove(args.id):
        raise AppError(f"없는 데이터입니다: id={args.id}", "recurring list로 id를 확인하세요.")
    print(f"[삭제 완료] id={args.id}")
    return 0


@command("recurring apply")
def recurring_apply(args: argparse.Namespace) -> int:
    created, skipped = apply_month(parse_month(args.month), RecurringStore(args.data_dir),
                                   _service(args))
    print(f"[완료] 생성 {created}건, 건너뜀 {skipped}건")
    return 0


@command("category add")
def category_add(args: argparse.Namespace) -> int:
    name = parse_name(input("카테고리명: "))
    _service(args).add_category(name)
    print(f"[저장 완료] category={name}")
    return 0


@command("category list")
def category_list(args: argparse.Namespace) -> int:
    for name in CategoryStore(args.data_dir).list_all():
        print(f"- {name}")
    return 0


@command("category remove")
def category_remove(args: argparse.Namespace) -> int:
    name = parse_name(input("카테고리명: "))
    moved = _service(args).remove_category(name, args.replace)
    if moved:
        print(f"거래 {moved}건을 {args.replace}(으)로 옮겼습니다.")
    print(f"[삭제 완료] category={name}")
    return 0


@handle_errors
def _run(args: argparse.Namespace) -> int:
    args.data_dir = Path(getattr(args, "data_dir", "data"))
    created = init_data_dir(args.data_dir)
    if created:
        print(f"[안내] 데이터 파일을 만들었습니다 ({args.data_dir}): {', '.join(created)}",
              file=sys.stderr)
    setup_logging(args.data_dir)
    key = " ".join(filter(None, (args.command, getattr(args, "action", None))))
    handler = HANDLERS.get(key)
    if handler is None:
        raise AppError(f"아직 지원하지 않는 명령입니다: {key}", "python -m budget_app -help")
    return handler(args)


def _tolerate_unencodable() -> None:
    """콘솔이 표현하지 못하는 문자는 대체 문자로 출력한다."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure:
            reconfigure(errors="replace")


def main(argv: list[str] | None = None) -> int:
    _tolerate_unencodable()
    try:
        args = build_parser().parse_args(argv)
    except SystemExit as exit_:
        return int(exit_.code or 0)
    try:
        return _run(args)
    finally:
        close_logging()
