from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path


class Failure(StrEnum):
    PREPARATION = "実行準備失敗"
    START = "起動失敗"
    EXIT = "計算異常終了"
    EMPTY = "出力なし"
    INVALID = "出力規約違反"
    COLLECTION = "結果取得失敗"
    CLEANUP = "作業領域の破棄失敗"


@dataclass(frozen=True)
class Diagnostic:
    cause: str
    excluded_name: str | None = None


@dataclass(frozen=True)
class Log:
    head: bytes = b""
    tail: bytes = b""
    omitted: bool = False

    def text_parts(self) -> tuple[str, ...]:
        parts = (self.head, self.tail) if self.omitted else (self.head + self.tail,)
        return tuple(part.decode("utf-8", errors="replace") for part in parts)


@dataclass(frozen=True)
class Output:
    name: str
    size: int
    path: Path


@dataclass
class Result:
    returncode: int | None = None
    stdout: Log = Log()
    stderr: Log = Log()
    failures: dict[Failure, list[Diagnostic]] = field(default_factory=dict)
    outputs: list[Output] = field(default_factory=list)

    def fail(self, reason: Failure, cause: str, excluded_name: str | None = None):
        self.failures.setdefault(reason, []).append(Diagnostic(cause, excluded_name))

    @property
    def success(self) -> bool:
        return not self.failures

    @property
    def possibly_incomplete(self) -> bool:
        return bool(self.outputs) and not self.success
