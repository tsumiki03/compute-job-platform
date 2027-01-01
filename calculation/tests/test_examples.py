from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from examples.phase2.run_acceptance import CASES, check_case


class Examples(TestCase):
    def test_cases(self):
        with TemporaryDirectory() as root:
            for index, case in enumerate(CASES, 1):
                with self.subTest(case=index), redirect_stdout(StringIO()) as output:
                    ok = check_case(Path(root) / str(index), *case)
                    self.assertTrue(ok, output.getvalue())
