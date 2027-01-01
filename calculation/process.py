"""子プロセスの起動と終了確認、標準出力・標準エラーの取得を担う。"""

import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import BinaryIO

from .types import Failure, Log, Result

HALF = 128 * 1024


def drain(pipe: BinaryIO) -> Log:
    """パイプを最後まで読み、先頭を固定しながら直近の末尾を保持する。

    上限を超えても読み取りを続け、子プロセスが書き込み待ちになるのを防ぐ。
    保持量をバイト単位で制限するため、文字への変換は表示時まで延期する。
    """
    head = bytearray()
    tail = bytearray()
    omitted = False
    while chunk := pipe.read(65536):
        remaining = HALF - len(head)
        head.extend(chunk[:remaining])
        tail.extend(chunk[remaining:])
        if len(tail) > HALF:
            omitted = True
            del tail[:-HALF]
    return Log(bytes(head), bytes(tail), omitted)


def execute(work: Path, result: Result) -> None:
    """作業領域の main.py を実行し、終了コード、両ログ、起動・終了時の障害を result に記録する。"""
    try:
        child = subprocess.Popen(
            [sys.executable, "-I", "-X", "utf8", "main.py"],
            cwd=work,
            # 親の認証情報を引き継がないよう、必要な環境変数だけを渡す。
            env={"LC_ALL": "C.UTF-8"},
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
    except OSError as exc:
        result.fail(Failure.START, str(exc))
        return

    with child, ThreadPoolExecutor(max_workers=2) as readers:
        # 片方のパイプが満杯になると子が終了できないため、待機前に両方の読み取りを開始する。
        stdout = readers.submit(drain, child.stdout)
        stderr = readers.submit(drain, child.stderr)
        result.returncode = child.wait()
        result.stdout = stdout.result()
        result.stderr = stderr.result()
    if result.returncode:
        result.fail(Failure.EXIT, f"終了コード {result.returncode}")
