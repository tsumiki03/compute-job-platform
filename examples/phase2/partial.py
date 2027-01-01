from pathlib import Path

Path("output/partial.txt").write_text("途中結果")
print("途中まで完了")
raise RuntimeError("確認用の例外")
