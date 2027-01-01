"""計算ごとの作業領域と、呼び出し元が結果を読むための一時領域を管理する。"""

import os
import shutil
import tempfile
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path
from typing import BinaryIO

from .filenames import filename_error
from .outputs import collect
from .process import execute
from .types import Failure, Result


def prepare(work: Path, program: BinaryIO, inputs: Mapping[str, BinaryIO]) -> int:
    """原本を作業領域にコピーし、空の出力先を用意する。

    Returns:
        出力先のディレクトリ記述子。収集後に呼び出し側で閉じる。

    Raises:
        ValueError: 入力が空、またはファイル名が規約に反する場合。
        OSError: 作業用ファイルの読み書きやディレクトリの準備に失敗した場合。
    """
    if not inputs:
        raise ValueError("入力がありません")
    with (work / "main.py").open("xb") as dest:
        shutil.copyfileobj(program, dest)
    (work / "input").mkdir()
    for name, stream in inputs.items():
        if error := filename_error(name):
            raise ValueError(f"{name!r} は使用不可 ({error})")
        with (work / "input" / name).open("xb") as dest:
            shutil.copyfileobj(stream, dest)
    output = work / "output"
    output.mkdir()
    # 削除後の inode 再利用を防ぎ、出力先の置き換えを検出する。
    return os.open(output, os.O_DIRECTORY | os.O_NOFOLLOW)


def run_in_workspace(program, inputs, store: Path, result: Result) -> None:
    """準備から結果収集までを行い、作業領域の破棄に失敗した場合も診断を残す。"""
    work = None
    try:
        try:
            work = Path(tempfile.mkdtemp(prefix="calculation-"))
            directory = prepare(work, program, inputs)
        except (OSError, ValueError) as exc:
            result.fail(Failure.PREPARATION, str(exc))
            return
        try:
            execute(work, result)
            # 異常終了でも途中結果を収集する。起動できなかった場合は収集しない。
            if result.returncode is not None:
                collect(directory, work / "output", store, result)
        finally:
            os.close(directory)
    finally:
        if work is not None:
            try:
                shutil.rmtree(work)
            except OSError as exc:
                result.fail(Failure.CLEANUP, str(exc))


@contextmanager
def run_calculation(
    program: BinaryIO, inputs: Mapping[str, BinaryIO]
) -> Iterator[Result]:
    """確認済みのプログラムを同期実行し、with 文で結果を提供する。

    子プロセスは呼び出し元と同じ OS 権限で動作する。ストリームは現在位置から
    読み取り、呼び出し元が閉じる。計算の失敗理由は結果に記録する。

    Args:
        program: 本人がローカルでの実行を許可した単一の Python ソース。
        inputs: 検証済みの元の名前をキーとする、1 件以上の入力ストリーム。

    Yields:
        作業領域の破棄を試みた後の実行結果。出力ファイルが必要な場合は
        with 文を抜ける前に別の場所へコピーする。

    Raises:
        OSError: with 文の終了時に結果保持領域の破棄に失敗した場合。
    """
    result = Result()
    try:
        store = tempfile.TemporaryDirectory(prefix="results-")
    except OSError as exc:
        result.fail(Failure.COLLECTION, str(exc))
        yield result
        return
    with store as root:
        run_in_workspace(program, inputs, Path(root), result)
        yield result
