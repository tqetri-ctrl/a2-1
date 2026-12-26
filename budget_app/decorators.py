"""공통 관심사: 예외 처리, 실행 로그, 실행 시간 측정."""
import contextlib
import functools
import logging
import sys
import time
from collections.abc import Callable
from pathlib import Path
from typing import ParamSpec

from budget_app.errors import AppError

P = ParamSpec("P")
logging.raiseExceptions = False  # 로그 쓰기 실패가 스택트레이스로 출력되지 않게 한다.
logger = logging.getLogger("budget_app")
logger.propagate = False
logger.setLevel(logging.INFO)
logger.addHandler(logging.NullHandler())


def setup_logging(data_dir: Path) -> None:
    close_logging()
    handler = logging.FileHandler(data_dir / "app.log", encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(message)s"))
    logger.addHandler(handler)


def close_logging() -> None:
    for handler in logger.handlers[:]:
        if isinstance(handler, logging.FileHandler):
            logger.removeHandler(handler)
            with contextlib.suppress(OSError):  # 로그를 못 써도 명령 결과는 유지한다.
                handler.close()


def report(cause: str, hint: str) -> int:
    print(f"[오류] {cause}", file=sys.stderr)
    print(f"[힌트] {hint}", file=sys.stderr)
    return 1


def handle_errors(function: Callable[P, int]) -> Callable[P, int]:
    """예외를 스택트레이스 없이 원인 + 힌트와 종료 코드 1로 바꾼다."""

    @functools.wraps(function)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> int:
        try:
            return function(*args, **kwargs)
        except AppError as error:
            return report(error.cause, error.hint)
        except (KeyboardInterrupt, EOFError):
            return report("입력이 중단되었습니다.", "저장되지 않았습니다. 명령을 다시 실행하세요.")
        except UnicodeDecodeError:
            return report("파일을 UTF-8로 읽을 수 없습니다.", "파일을 UTF-8 인코딩으로 다시 저장하세요.")
        except OSError as error:
            return report(f"파일을 처리할 수 없습니다: {error}", "경로, 권한, 다른 프로그램의 사용 여부를 확인하세요.")
        except Exception as error:  # 마지막 방어선: 상세 내용은 로그에만 남긴다.
            logger.exception("unexpected error")
            return report(f"예상하지 못한 오류가 발생했습니다: {type(error).__name__}",
                          "data 폴더의 app.log를 확인하세요.")

    return wrapper


def log_call(function: Callable[P, int]) -> Callable[P, int]:
    @functools.wraps(function)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> int:
        logger.info("start %s", function.__name__)
        try:
            code = function(*args, **kwargs)
        except BaseException as error:
            logger.info("failed %s: %s", function.__name__, type(error).__name__)
            raise
        logger.info("end %s code=%d", function.__name__, code)
        return code

    return wrapper


def measure_time(function: Callable[P, int]) -> Callable[P, int]:
    @functools.wraps(function)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> int:
        start = time.perf_counter()
        try:
            return function(*args, **kwargs)
        finally:
            logger.info("%s took %.1f ms", function.__name__, (time.perf_counter() - start) * 1000)

    return wrapper
