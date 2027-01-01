import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import BinaryIO

from .types import Failure, Log, Result

HALF = 128 * 1024


def drain(pipe: BinaryIO) -> Log:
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
    try:
        child = subprocess.Popen(
            [sys.executable, "-I", "-X", "utf8", "main.py"],
            cwd=work,
            env={"LC_ALL": "C.UTF-8"},
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
    except OSError as exc:
        result.fail(Failure.START, str(exc))
        return

    with child, ThreadPoolExecutor(max_workers=2) as readers:
        stdout = readers.submit(drain, child.stdout)
        stderr = readers.submit(drain, child.stderr)
        result.returncode = child.wait()
        result.stdout = stdout.result()
        result.stderr = stderr.result()
    if result.returncode:
        result.fail(Failure.EXIT, f"終了コード {result.returncode}")
