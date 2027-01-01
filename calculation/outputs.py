"""出力先の直下を検証し、提供できるファイルを作業領域から退避する。"""

import os
import stat
from pathlib import Path

from .filenames import filename_error
from .types import Failure, Output, Result


class ReadError(Exception):
    """取得元だけの障害。保持先の OSError は収集全体で処理する。"""


def copy_output(directory: int, name: str, target: Path) -> Output:
    """出力を分割してコピーし、書き込みが完了したファイルの情報を返す。

    Raises:
        ReadError: 取得元を開けない、通常ファイルでない、または読み取れない場合。
        OSError: 保持先への書き込みなど、収集全体を中止する障害が起きた場合。
    """
    # 検査後にリンクや FIFO に変わっても、リンクをたどらず、開く際に待ち続けない。
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    try:
        fd = os.open(name, flags, dir_fd=directory)
    except OSError as exc:
        raise ReadError(str(exc)) from exc
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ReadError("取得時にファイル種別が変化")
        with target.open("xb") as dest:
            while True:
                try:
                    chunk = os.read(fd, 65536)
                except OSError as exc:
                    raise ReadError(str(exc)) from exc
                if not chunk:
                    break
                dest.write(chunk)
            size = dest.tell()
    finally:
        os.close(fd)
    return Output(name, size, target)


def collect(directory: int, path: Path, store: Path, result: Result) -> None:
    """出力先を照合し、適合したファイルと診断を result に集約する。

    Args:
        directory: 計算開始前に開いた出力ディレクトリの記述子。
        path: 計算終了時に置き換えの有無を調べる出力先のパス。
        store: 作業領域を破棄した後もコピーを保持するディレクトリ。
        result: 終了コードを参照し、取得結果と失敗理由を追記する対象。
    """
    try:
        try:
            current = path.lstat()
        except FileNotFoundError:
            result.fail(Failure.INVALID, "出力先が消失", "output/")
            return
        if not os.path.samestat(current, os.fstat(directory)):
            result.fail(Failure.INVALID, "出力先が置き換えられた", "output/")
            return

        names = sorted(os.listdir(directory))
        # 全件違反と空の出力先を区別するため、除外前の一覧で判定する。
        if not names and result.returncode == 0:
            result.fail(Failure.EMPTY, "output/ が空")
        for name in names:
            error = filename_error(name)
            if error:
                result.fail(Failure.INVALID, error, name)
                continue
            try:
                mode = os.stat(name, dir_fd=directory, follow_symlinks=False).st_mode
            except OSError as exc:
                result.fail(Failure.COLLECTION, str(exc), name)
                continue
            if not stat.S_ISREG(mode):
                result.fail(
                    Failure.INVALID, f"通常ファイル以外 ({stat.filemode(mode)})", name
                )
                continue
            try:
                output = copy_output(directory, name, store / name)
            except ReadError as exc:
                (store / name).unlink(missing_ok=True)
                result.fail(Failure.COLLECTION, str(exc), name)
            else:
                result.outputs.append(output)
    except OSError as exc:
        # 収集全体の障害では取得済みの分も提供せず、ログと診断は残す。
        result.outputs.clear()
        result.fail(Failure.COLLECTION, str(exc))
