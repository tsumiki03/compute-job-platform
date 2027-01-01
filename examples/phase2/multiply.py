"""CSV の値に JSON で指定した倍率を掛け、計算結果と集計を別々に出力する例。"""

import csv
import json
from pathlib import Path

factor = json.loads(Path("input/config.json").read_text())["factor"]
with Path("input/data.csv").open(newline="") as source:
    values = [int(row["value"]) * factor for row in csv.DictReader(source)]
with Path("output/result.csv").open("w", newline="") as dest:
    writer = csv.writer(dest, lineterminator="\n")
    writer.writerow(["value"])
    writer.writerows([v] for v in values)
summary = {
    "count": len(values),
    "sum": sum(values),
    "average": sum(values) / len(values),
}
Path("output/summary.json").write_text(json.dumps(summary))
print("計算完了")
