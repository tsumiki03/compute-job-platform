"""入出力に共通のファイル名規約を検証する。"""

import unicodedata


def filename_error(name: str) -> str | None:
    """名前を変更せず、最初に見つかった違反の理由を返す。適合時は None を返す。"""
    if not name or name in {".", ".."}:
        return "空または予約された名前"
    if "/" in name or "\\" in name:
        return "パス区切り文字"
    if any(unicodedata.category(c) == "Cc" for c in name):
        return "制御文字"
    if name.strip() != name:
        return "先頭または末尾の空白"
    if name.endswith("."):
        return "末尾のピリオド"
    try:
        if len(name.encode()) > 255:
            return "255バイト超過"
    except UnicodeEncodeError:
        return "UTF-8で表現できない名前"
    return None
