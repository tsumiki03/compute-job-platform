from unittest import TestCase

from calculation.filenames import filename_error


class Names(TestCase):
    def test_allowed(self):
        for name in ("日本 語", ".metadata", "A", "a", "字" * 85):
            self.assertIsNone(filename_error(name), name)

    def test_forbidden(self):
        for name in (
            "",
            ".",
            "..",
            "a/b",
            "a\\b",
            " x",
            "x　",
            "x.",
            "a\0",
            "b\x85",
            "\udcff",
            "字" * 85 + "a",
        ):
            self.assertTrue(filename_error(name), repr(name))
