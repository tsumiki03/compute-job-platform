"""ログ保持の境界条件と実際の子プロセスとの連携を検証する。"""

from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from calculation.process import drain, execute
from calculation.types import Failure, Result


class Process(TestCase):
    """ログの保持内容と起動時の環境を確認する。"""

    def test_boundary(self):
        """保持上限の前後で省略フラグと保持するバイト列を照合する。"""
        for n in (262143, 262144, 262145):
            data = bytes(range(251)) * 1045
            data = data[:n]
            log = drain(BytesIO(data))
            self.assertEqual(log.omitted, n > 262144)
            self.assertEqual(
                log.head + log.tail,
                data if n <= 262144 else data[:131072] + data[-131072:],
            )

    def test_decode(self):
        """連続した文字の復元と、省略による分断や不正バイトの置換を区別する。"""
        prefix = b"a" * 131071
        data = prefix + "字".encode()
        self.assertEqual(drain(BytesIO(data)).text_parts(), (data.decode(),))
        log = drain(BytesIO(data + b"x" * 131072 + b"\xff"))
        head, tail = log.text_parts()
        self.assertTrue(head.endswith("�") and tail.endswith("�"))

    @patch.dict("os.environ", {"FAKE_TOKEN": "test-only"})
    def test_parallel(self):
        """親の架空の認証情報を渡さず、大量の両ログを取得して指定コードで終了できる。"""
        with TemporaryDirectory() as root:
            Path(root, "main.py").write_text("""
import os, sys
assert sys.flags.isolated and not sys.stdin.read()
assert 'FAKE_TOKEN' not in os.environ
for i in range(64):
    sys.stdout.buffer.write(bytes([i])*65536)
    sys.stderr.buffer.write(bytes([i+1])*65536)
raise SystemExit(7)
""")
            result = Result()
            execute(Path(root), result)
            self.assertEqual(result.returncode, 7)
            self.assertEqual(list(result.failures), [Failure.EXIT])
            for offset, log in enumerate((result.stdout, result.stderr)):
                self.assertTrue(log.omitted)
                for part, start in ((log.head, offset), (log.tail, offset + 62)):
                    self.assertEqual(
                        part, bytes([start]) * 65536 + bytes([start + 1]) * 65536
                    )
