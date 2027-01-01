"""準備から結果の利用終了までを、実際の子プロセスと障害の注入で検証する。"""

import os
import shutil
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from calculation import run_calculation
from calculation.types import Failure as F

HEADER = """import os, sys
from pathlib import Path
out = Path("output")
assert Path(__file__).name == "main.py" and out.is_dir() and not list(out.iterdir())
print(Path.cwd())
"""
VALID = "(out/'ok').touch()\n"
INVALID = """(out/'sub').mkdir()
(out/'sub/file').touch()
(out/'link').symlink_to('../input/x')
os.mkfifo(out/'pipe')
(out/'bad.').touch()
"""


def run(code, inputs=None):
    """空の出力先を確認し、破棄の検証用に作業パスを標準出力へ記録するコードを先頭に付ける。"""
    return run_calculation(
        BytesIO((HEADER + code).encode()),
        inputs if inputs is not None else {"x": BytesIO(b"x")},
    )


class Runner(TestCase):
    """同期実行の成否と、失敗後も提供できる情報を確認する。"""

    def check(self, r, *reasons):
        """失敗理由の過不足と作業領域の破棄を確認し、名前ごとの出力内容を返す。"""
        self.assertEqual(set(r.failures), set(reasons), r)
        self.assertEqual(r.success, not reasons)
        if r.returncode is not None and F.CLEANUP not in reasons:
            self.assertFalse(Path(r.stdout.head.splitlines()[0].decode()).exists())
        return {o.name: o.path.read_bytes() for o in r.outputs}

    def test_copies(self):
        """大きなバイナリの名前と内容を保ち、作業用コピーの変更から原本を守る。"""
        for n in (1, 2):
            data = bytes(range(256)) * 512 + bytes([n])
            inputs = {
                name: BytesIO(data)
                for name in ("日本 語", ".hidden", "A", "a", "字" * 85)
            }
            with run(
                """
Path('temp').touch()
for p in Path('input').iterdir():
    (out/p.name).write_bytes(p.read_bytes())
    p.write_bytes(b'changed')
print('警告',file=sys.stderr)
""",
                inputs,
            ) as r:
                self.assertEqual(self.check(r), dict.fromkeys(inputs, data))
                self.assertTrue(all(o.size == len(data) for o in r.outputs))
                self.assertTrue(all(i.getvalue() == data for i in inputs.values()))
                self.assertEqual(r.stderr.head, "警告\n".encode())
                self.assertEqual(len(r.stdout.head.splitlines()), 1)
            self.assertFalse(r.outputs[0].path.parent.exists())

    def test_empty(self):
        """出力先が空のときの終了コード別の判定と、空ファイルの扱いを確認する。"""
        with run("") as r:
            self.assertEqual(self.check(r, F.EMPTY), {})
        with run("sys.exit(3)") as r:
            self.assertEqual(self.check(r, F.EXIT), {})
            self.assertEqual(r.returncode, 3)
        with run(VALID) as r:
            self.assertEqual(self.check(r), {"ok": b""})

    def test_mixed(self):
        """異常終了と規約違反が重なっても全理由と適合ファイルを保持する。"""
        for valid, invalid, exit_code in [
            (False, True, 0),
            (True, True, 0),
            (True, True, 5),
            (True, False, 5),
        ]:
            code = (
                VALID * valid
                + INVALID * invalid
                + f"print('err',file=sys.stderr)\nsys.exit({exit_code})"
            )
            with run(code) as r:
                reasons = ([F.INVALID] if invalid else []) + (
                    [F.EXIT] if exit_code else []
                )
                self.assertEqual(self.check(r, *reasons), {"ok": b""} if valid else {})
                self.assertEqual(r.possibly_incomplete, valid)
                self.assertEqual(r.stderr.head, b"err\n")
                if invalid:
                    self.assertEqual(
                        {d.excluded_name for d in r.failures[F.INVALID]},
                        {"sub", "link", "pipe", "bad."},
                    )

    def test_replaced(self):
        """出力先の消失と、同名の別ディレクトリやリンクへの置き換えを検出する。"""
        for action in ("pass", "out.mkdir()", "out.symlink_to('input')", "out.touch()"):
            with run("out.rmdir()\n" + action) as r:
                self.assertEqual(self.check(r, F.INVALID), {})

    def test_one_log(self):
        """標準出力の省略が標準エラーに影響しないことを確認する。"""
        with run(VALID + "print('x'*300000)\nprint('small',file=sys.stderr)") as r:
            self.check(r)
            self.assertTrue(r.stdout.omitted)
            self.assertFalse(r.stderr.omitted)
            self.assertEqual(r.stderr.head, b"small\n")

    def test_prepare_start(self):
        """準備失敗と起動失敗を区別し、どちらでも作業領域を破棄する。"""
        with TemporaryDirectory() as tmp, patch("tempfile.tempdir", tmp):
            for inputs in ({}, {"../x": BytesIO()}):
                with run(VALID, inputs) as r:
                    self.check(r, F.PREPARATION)
                    self.assertIsNone(r.returncode)
                    self.assertEqual(len(os.listdir(tmp)), 1)
            with (
                patch("subprocess.Popen", side_effect=OSError("start")),
                run(VALID) as r,
            ):
                self.check(r, F.START)
                self.assertIsNone(r.returncode)
                self.assertEqual(len(os.listdir(tmp)), 1)
            self.assertFalse(os.listdir(tmp))

    def test_cleanup(self):
        """作業領域の破棄に失敗しても、取得済みの結果と先行する診断を残す。"""
        remove = shutil.rmtree

        def blocked(path, *args, **kwargs):
            """結果保持領域の後処理には影響させず、作業領域の削除だけを失敗させる。"""
            if Path(path).name.startswith("calculation-"):
                raise OSError("cleanup")
            return remove(path, *args, **kwargs)

        with (
            TemporaryDirectory() as tmp,
            patch("tempfile.tempdir", tmp),
            patch("shutil.rmtree", blocked),
        ):
            for extra in (False, True):
                with run(VALID + (INVALID + "sys.exit(1)") * extra) as r:
                    reasons = [F.CLEANUP] + ([F.INVALID, F.EXIT] if extra else [])
                    self.assertEqual(self.check(r, *reasons), {"ok": b""})
                    self.assertTrue(Path(r.stdout.head.decode().strip()).exists())

    def test_caller_exception(self):
        """呼び出し側で例外が発生しても結果保持領域を破棄する。"""
        with self.assertRaisesRegex(RuntimeError, "caller"), run(VALID) as r:
            root = r.outputs[0].path.parent
            raise RuntimeError("caller")
        self.assertFalse(root.exists())

    def test_read_failure(self):
        """読み取り開始時と途中のどちらで失敗しても、対象だけを除外して後続を取得する。"""
        original = os.read
        for offset in (0, 65536):

            def broken(fd, n, offset=offset):
                """取得元 b の指定位置だけで読み取り障害を起こす。"""
                if (
                    os.readlink(f"/proc/self/fd/{fd}").endswith("/output/b")
                    and os.lseek(fd, 0, 1) == offset
                ):
                    raise OSError("read failed")
                return original(fd, n)

            with (
                patch("os.read", broken),
                run("for name in 'abc': (out/name).write_bytes(b'x'*70000)") as r,
            ):
                self.assertEqual(
                    self.check(r, F.COLLECTION), dict.fromkeys("ac", b"x" * 70000)
                )
                (issue,) = r.failures[F.COLLECTION]
                self.assertEqual(issue.excluded_name, "b")
                self.assertIn("read failed", issue.cause)
                self.assertFalse((r.outputs[0].path.parent / "b").exists())

    def test_global_failure(self):
        """共通の保持先や一覧取得の障害では、取得済みの分も提供しない。"""
        original = Path.open

        def broken(path, mode="r", *args, **kwargs):
            """先行ファイルの保存を確認してから z の書き込みを失敗させる。"""
            file = original(path, mode, *args, **kwargs)
            if path.name == "z" and mode == "xb":
                self.assertTrue((path.parent / "ok").exists())
                file.write = lambda data: self.fail_write()
            return file

        with (
            patch.object(Path, "open", broken),
            run(VALID + INVALID + "(out/'z').write_bytes(b'x')") as r,
        ):
            self.assertEqual(self.check(r, F.INVALID, F.COLLECTION), {})
            self.assertIn("disk", r.failures[F.COLLECTION][0].cause)
        with patch("os.listdir", side_effect=OSError("listing")), run(VALID) as r:
            self.assertEqual(self.check(r, F.COLLECTION), {})
        with (
            patch("tempfile.TemporaryDirectory", side_effect=OSError("storage")),
            run(VALID) as r,
        ):
            self.assertEqual(self.check(r, F.COLLECTION), {})
            self.assertIsNone(r.returncode)

    def fail_write(self):
        """保持先への書き込み障害を再現する。"""
        raise OSError("disk")

    def test_repeat(self):
        """連続実行で前回の入力・出力・ログが混入しないことを確認する。"""
        for name in ("first", "second"):
            with run(
                """
p, = Path("input").iterdir()
print(p.name, file=sys.stderr)
(out/p.name).touch()
""",
                {name: BytesIO()},
            ) as r:
                self.assertEqual(self.check(r), {name: b""})
                self.assertEqual(r.stderr.head, (name + "\n").encode())

    def test_store_cleanup_notification(self):
        """結果保持領域の破棄失敗は呼び出し元に例外で通知する。"""
        with (
            TemporaryDirectory() as tmp,
            patch("tempfile.tempdir", tmp),
            self.assertRaisesRegex(OSError, "store cleanup"),
            patch(
                "tempfile.TemporaryDirectory.cleanup",
                side_effect=OSError("store cleanup"),
            ),
            run(VALID) as r,
        ):
            self.check(r)
