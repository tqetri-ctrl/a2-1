class AppError(Exception):
    """사용자에게 원인과 해결 힌트를 보여 주는 오류."""

    def __init__(self, cause: str, hint: str) -> None:
        super().__init__(cause)
        self.cause = cause
        self.hint = hint
