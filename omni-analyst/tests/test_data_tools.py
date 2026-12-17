import csv
import sys
import tempfile
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from omni import data_tools


def make_csv(path: Path, encoding: str = "utf-8") -> None:
    rows = [
        ["المدينة", "المنتج", "المبيعات", "الكمية"],
        ["القاهرة", "لابتوب", "1200.5", "3"],
        ["الجيزة", "هاتف", "800", "5"],
        ["القاهرة", "هاتف", "450.25", "2"],
        ["إسكندرية", "لابتوب", "2100", "4"],
        ["الجيزة", "لابتوب", "950", "1"],
    ]
    with open(path, "w", encoding=encoding, newline="") as f:
        csv.writer(f).writerows(rows)


def inject(path: str, name: str) -> None:
    df = data_tools._read_csv(path)
    data_tools._STATE.update(df=df, view=None, file_name=name, file_id="test-id")


def approx(a: float, b: float, tol: float = 1e-6) -> bool:
    return abs(a - b) <= tol


def run() -> int:
    failures = []
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp) / "sales.csv"
        make_csv(p)
        inject(str(p), "sales.csv")

        d = data_tools.describe_columns()
        if d["rows_in_view"] != 5:
            failures.append(f"describe rows: {d['rows_in_view']} != 5")
        if "المبيعات" not in d["columns"]:
            failures.append("describe missing المبيعات column")
        if "stats" not in d["columns"]["المبيعات"]:
            failures.append("المبيعات should be numeric with stats")

        f = data_tools.filter_rows("المبيعات", "gt", "1000")
        if f["rows_matched"] != 2:
            failures.append(f"filter gt 1000: {f['rows_matched']} != 2")

        data_tools.reset_view()
        g = data_tools.group_aggregate("المدينة", metric="المبيعات", agg="sum")
        by_city = {r["المدينة"]: r["sum"] for r in g["rows"]}
        if not (approx(by_city["القاهرة"], 1650.75) and approx(by_city["الجيزة"], 1750.0) and approx(by_city["إسكندرية"], 2100.0)):
            failures.append(f"group sum by city wrong: {by_city}")

        data_tools.reset_view()
        f2 = data_tools.filter_rows("المنتج", "contains", "هات")
        if f2["rows_matched"] != 2:
            failures.append(f"filter contains: {f2['rows_matched']} != 2")
        data_tools.reset_view()

        c = data_tools.group_aggregate("المنتج", agg="count")
        counts = {r["المنتج"]: r["count"] for r in c["rows"]}
        if counts != {"لابتوب": 3, "هاتف": 2}:
            failures.append(f"group count wrong: {counts}")

        mean = data_tools.group_aggregate("المدينة", metric="الكمية", agg="mean")
        by_mean = {r["المدينة"]: r["mean"] for r in mean["rows"]}
        if not approx(by_mean["القاهرة"], 2.5):
            failures.append(f"group mean wrong: {by_mean}")

        try:
            data_tools.filter_rows("غير_موجود", "eq", "1")
            failures.append("unknown column should raise ValueError")
        except ValueError:
            pass
        try:
            data_tools.filter_rows("المبيعات", "gt", "abc")
            failures.append("non-numeric compare should raise ValueError")
        except ValueError:
            pass

        p2 = Path(tmp) / "arabic_cp1256.csv"
        make_csv(p2, encoding="cp1256")
        df2 = data_tools._read_csv(str(p2))
        if list(df2.columns)[0] != "المدينة":
            failures.append(f"cp1256 decoding failed: {list(df2.columns)}")

        data_tools._STATE.update(df=None, view=None)
        try:
            data_tools.describe_columns()
            failures.append("describe without df should raise LookupError")
        except LookupError:
            pass

    if failures:
        print("FAILED:")
        for f3 in failures:
            print(" -", f3)
        return 1
    print("all data-tools tests passed")
    return 0


if __name__ == "__main__":
    sys.exit(run())
