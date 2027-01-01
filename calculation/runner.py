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
    """確認済みコードを同期実行する。結果パスは with 内のみ有効。"""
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
