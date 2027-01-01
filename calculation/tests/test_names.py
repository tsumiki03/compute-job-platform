"""ファイルシステム上に作成できない名前も検証関数に直接渡す。"""

from unittest import TestCase

from calculation.filenames import filename_error


class Names(TestCase):
    """入出力に共通の名前の許容範囲を確認する。"""

    def test_allowed(self):
        """日本語や隠しファイル、UTF-8 で上限ちょうどの名前を許容する。"""
        for name in ("日本 語", ".metadata", "A", "a", "字" * 85):
            self.assertIsNone(filename_error(name), name)

    def test_forbidden(self):
        """禁止形式、不正な文字、バイト数超過を拒否する。"""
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
