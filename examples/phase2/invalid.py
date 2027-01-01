"""適合ファイルと禁止されたサブディレクトリを同時に生成する例。"""

from pathlib import Path

Path("output/valid.txt").write_text("適合")
Path("output/sub").mkdir()
print("サブディレクトリを生成")
