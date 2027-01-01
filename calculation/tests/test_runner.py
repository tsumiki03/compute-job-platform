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
    return run_calculation(
        BytesIO((HEADER + code).encode()),
        inputs if inputs is not None else {"x": BytesIO(b"x")},
    )


class Runner(TestCase):
    def check(self, r, *reasons):
        self.assertEqual(set(r.failures), set(reasons), r)
        self.assertEqual(r.success, not reasons)
        if r.returncode is not None and F.CLEANUP not in reasons:
            self.assertFalse(Path(r.stdout.head.splitlines()[0].decode()).exists())
        return {o.name: o.path.read_bytes() for o in r.outputs}

    def test_copies(self):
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
        with run("") as r:
            self.assertEqual(self.check(r, F.EMPTY), {})
        with run("sys.exit(3)") as r:
            self.assertEqual(self.check(r, F.EXIT), {})
            self.assertEqual(r.returncode, 3)
        with run(VALID) as r:
            self.assertEqual(self.check(r), {"ok": b""})

    def test_mixed(self):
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
        for action in ("pass", "out.mkdir()", "out.symlink_to('input')", "out.touch()"):
            with run("out.rmdir()\n" + action) as r:
                self.assertEqual(self.check(r, F.INVALID), {})

    def test_one_log(self):
        with run(VALID + "print('x'*300000)\nprint('small',file=sys.stderr)") as r:
            self.check(r)
            self.assertTrue(r.stdout.omitted)
            self.assertFalse(r.stderr.omitted)
            self.assertEqual(r.stderr.head, b"small\n")

    def test_prepare_start(self):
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
        remove = shutil.rmtree

        def blocked(path, *args, **kwargs):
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
        with self.assertRaisesRegex(RuntimeError, "caller"), run(VALID) as r:
            root = r.outputs[0].path.parent
            raise RuntimeError("caller")
        self.assertFalse(root.exists())

    def test_read_failure(self):
        original = os.read
        for offset in (0, 65536):

            def broken(fd, n, offset=offset):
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
        original = Path.open

        def broken(path, mode="r", *args, **kwargs):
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
        raise OSError("disk")

    def test_repeat(self):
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
