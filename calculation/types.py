"""計算の成否、診断、ログ、取得したファイルを表す。"""

from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path


class Failure(StrEnum):
    """同じ計算で複数記録できる失敗理由の分類。"""

    PREPARATION = "実行準備失敗"
    START = "起動失敗"
    EXIT = "計算異常終了"
    EMPTY = "出力なし"
    INVALID = "出力規約違反"
    COLLECTION = "結果取得失敗"
    CLEANUP = "作業領域の破棄失敗"


@dataclass(frozen=True)
class Diagnostic:
    """失敗の具体的な原因と、個別に除外した対象がある場合はその名前を保持する。"""

    cause: str
    excluded_name: str | None = None


@dataclass(frozen=True)
class Log:
    """単一の出力ストリームから保持した先頭・末尾のバイト列と中間の省略有無。"""

    head: bytes = b""
    tail: bytes = b""
    omitted: bool = False

    def text_parts(self) -> tuple[str, ...]:
        """表示用の UTF-8 文字列を、省略時は前後の 2 部分に分けて返す。

        省略がなければ結合してから復号し、保持領域の境界をまたぐ文字を保存する。
        省略で分断された文字や不正なバイト列は置換文字で表示する。
        """
        parts = (self.head, self.tail) if self.omitted else (self.head + self.tail,)
        return tuple(part.decode("utf-8", errors="replace") for part in parts)


@dataclass(frozen=True)
class Output:
    """取得済みファイルの元の名前、バイト数、with 文内で有効なコピーのパス。"""

    name: str
    size: int
    path: Path


@dataclass
class Result:
    """1 件の計算で得た情報を、失敗時も含めて呼び出し元に渡す。

    Attributes:
        returncode: 子プロセスの終了コード。取得できなかった場合は None。
        stdout: 標準出力の保持内容。
        stderr: 標準エラーの保持内容。
        failures: 失敗理由ごとにまとめた診断の一覧。
        outputs: コピーが完了し、呼び出し元に提供できるファイルの一覧。
    """

    returncode: int | None = None
    stdout: Log = Log()
    stderr: Log = Log()
    failures: dict[Failure, list[Diagnostic]] = field(default_factory=dict)
    outputs: list[Output] = field(default_factory=list)

    def fail(self, reason: Failure, cause: str, excluded_name: str | None = None):
        """同じ理由の既存の診断を残したまま、新たな診断を追加する。"""
        self.failures.setdefault(reason, []).append(Diagnostic(cause, excluded_name))

    @property
    def success(self) -> bool:
        """作業領域の破棄を含む全工程で失敗が記録されなかったかを示す。"""
        return not self.failures

    @property
    def possibly_incomplete(self) -> bool:
        """失敗した計算に提供可能な出力があり、不完全な可能性を伝える必要があるかを示す。"""
        return bool(self.outputs) and not self.success
