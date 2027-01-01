"""途中結果を書き出してから意図的に例外を発生させる例。"""

from pathlib import Path

Path("output/partial.txt").write_text("途中結果")
print("途中まで完了")
raise RuntimeError("確認用の例外")
