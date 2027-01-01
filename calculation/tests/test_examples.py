"""本人確認用の計算例を自動検証する。"""

from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from examples.phase2.run_acceptance import CASES, check_case


class Examples(TestCase):
    """受け入れ用スクリプトと共通の期待値を使う。"""

    def test_cases(self):
        """計算失敗を期待するケースも含め、各ケースを一時領域で照合する。"""
        with TemporaryDirectory() as root:
            for index, case in enumerate(CASES, 1):
                with self.subTest(case=index), redirect_stdout(StringIO()) as output:
                    ok = check_case(Path(root) / str(index), *case)
                    self.assertTrue(ok, output.getvalue())
