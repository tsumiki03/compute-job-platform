"""本人確認用の計算例を実行し、期待値との一致を計算の成否と分けて報告する。"""

import json
import shutil
import tempfile
from pathlib import Path

from calculation import run_calculation
from calculation.types import Failure

HERE = Path(__file__).resolve().parent
CASES = [
    (
        "multiply",
        "double",
        None,
        {
            "result.csv": "value\n20\n40\n60\n",
            "summary.json": {"count": 3, "sum": 120, "average": 40},
        },
    ),
    (
        "multiply",
        "triple",
        None,
        {
            "result.csv": "value\n30\n60\n90\n",
            "summary.json": {"count": 3, "sum": 180, "average": 60},
        },
    ),
    ("empty", "double", Failure.EMPTY, {}),
    ("partial", "double", Failure.EXIT, {"partial.txt": "途中結果"}),
    ("invalid", "double", Failure.INVALID, {"valid.txt": "適合"}),
]


def check_case(folder, program, config, reason, expected):
    """1 ケースの診断を表示し、結果を保存して期待値と照合する。

    Args:
        folder: このケース用に新規作成する保存先。
        program: 計算プログラムの拡張子を除いた名前。
        config: 倍率を指定する JSON ファイルの拡張子を除いた名前。
        reason: 期待する失敗理由。成功を期待する場合は None。
        expected: 出力名ごとの期待内容。集計 JSON は解析後の値で比較する。

    Returns:
        計算状態、ログ、取得結果がケースの期待条件を満たせば True。
    """
    folder.mkdir()
    print(f"\n{folder.name} {program} ({config})  確認先 {folder}")
    with (
        (HERE / f"{program}.py").open("rb") as source,
        (HERE / "data.csv").open("rb") as data,
        (HERE / f"{config}.json").open("rb") as settings,
        run_calculation(source, {"data.csv": data, "config.json": settings}) as result,
    ):
        print(
            "計算",
            "成功" if result.success else "失敗",
            "終了コード",
            result.returncode,
        )
        print("失敗理由", ", ".join(result.failures) or "なし")
        for issues in result.failures.values():
            for issue in issues:
                print(
                    issue.cause,
                    f"除外 {issue.excluded_name!r}" if issue.excluded_name else "",
                )
        if result.possibly_incomplete:
            print("注意：結果は不完全な可能性があります")
        for label, log in (("stdout", result.stdout), ("stderr", result.stderr)):
            print(label, "省略あり" if log.omitted else "省略なし")
            for part in log.text_parts():
                print(part)
        actual = {}
        print("結果", len(result.outputs), "件")
        for item in result.outputs:
            path = folder / item.name
            shutil.copyfile(item.path, path)
            content = path.read_text()
            print(item.name, item.size, "bytes", content)
            actual[item.name] = (
                json.loads(content) if item.name == "summary.json" else content
            )
        abnormal = reason == Failure.EXIT
        return (
            result.success == (reason is None)
            and result.returncode == int(abnormal)
            and list(result.failures) == ([reason] if reason else [])
            and result.possibly_incomplete == bool(reason and expected)
            and actual == expected
            and bool(result.stdout.head)
            and not result.stdout.omitted
            and not result.stderr.omitted
            and (
                "確認用の例外" in result.stderr.text_parts()[0]
                if abnormal
                else not result.stderr.head
            )
            and (
                reason != Failure.INVALID
                or result.failures[reason][0].excluded_name == "sub"
            )
        )


def main():
    """実行ごとに保存先を分け、全ケースが期待どおりなら終了コード 0、それ以外は 1 を返す。"""
    base = HERE.parents[1] / "var/acceptance"
    base.mkdir(parents=True, exist_ok=True)
    root = Path(tempfile.mkdtemp(dir=base))
    passed = 0
    for index, case in enumerate(CASES, 1):
        try:
            ok = check_case(root / str(index), *case)
        except (OSError, ValueError) as exc:
            print(exc)
            ok = False
        print("PASS" if ok else "FAIL")
        passed += int(bool(ok))
    print(f"\nPASS {passed}/{len(CASES)}  FAIL {len(CASES) - passed}")
    return int(passed != len(CASES))


if __name__ == "__main__":
    raise SystemExit(main())
