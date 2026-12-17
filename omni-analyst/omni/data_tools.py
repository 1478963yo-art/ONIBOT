import csv
from typing import Literal, Optional

import pandas as pd

from omni import drive

_STATE: dict = {"df": None, "view": None, "file_name": None, "file_id": None}

_PRE_COLS = 10
_PREVIEW_ROWS = 10

AggFunc = Literal["sum", "mean", "count", "min", "max", "median"]
FilterOp = Literal["eq", "ne", "gt", "ge", "lt", "le", "contains", "startswith", "in", "notna"]


def _require_df() -> pd.DataFrame:
    if _STATE["df"] is None:
        raise LookupError("No CSV loaded. Call load_csv_from_drive first, or ask the user for the file name.")
    return _STATE["df"]


def _view() -> pd.DataFrame:
    return _STATE["view"] if _STATE["view"] is not None else _STATE["df"]


def _detect_sep(path: str) -> str:
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        sample = f.read(4096)
    try:
        return csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
    except csv.Error:
        return ","


def _read_csv(path: str) -> pd.DataFrame:
    last_error: Exception | None = None
    for encoding in ("utf-8", "utf-8-sig", "cp1256", "latin-1"):
        try:
            return pd.read_csv(path, encoding=encoding, sep=None, engine="python")
        except UnicodeDecodeError as e:
            last_error = e
    raise last_error


def load_csv_from_drive(file_name: str) -> dict:
    """Load a CSV file from the user's Google Drive by (part of) its name and make it the working dataset.

    Call list_drive_csv_files first when unsure of the name. If several files match, returns the
    candidates and loads nothing.
    """
    matches = drive.find_csv_files(file_name, limit=6)
    if not matches:
        raise LookupError(f"No file in Google Drive matches {file_name!r}. Call list_drive_csv_files to see candidates.")
    if len(matches) > 1:
        names = [{"id": m["id"], "name": m["name"]} for m in matches]
        return {"loaded": False, "message": "Several files match. Ask the user which one, or retry with a more exact name.", "candidates": names}
    match = matches[0]
    path = drive.download_file(match["id"], match["name"])
    df = _read_csv(path)
    _STATE.update(df=df, view=None, file_name=match["name"], file_id=match["id"])
    return {
        "loaded": True,
        "file_name": match["name"],
        "rows": int(len(df)),
        "columns": list(map(str, df.columns)),
    }


def list_drive_csv_files(query: str = "") -> dict:
    """List CSV-like files in the user's Google Drive whose name contains the query. Empty query lists recent files."""
    matches = drive.find_csv_files(query, limit=15)
    return {"files": [{"id": m["id"], "name": m["name"], "size_bytes": m.get("size")} for m in matches]}


def describe_columns() -> dict:
    """Describe the working dataset: column types, missing values, unique counts, numeric stats and a sample."""
    df = _require_df()
    v = _view()
    info = {}
    for col in v.columns:
        s = v[col]
        entry = {
            "dtype": str(s.dtype),
            "non_null": int(s.notna().sum()),
            "null": int(s.isna().sum()),
            "unique": int(s.nunique(dropna=True)),
        }
        if pd.api.types.is_numeric_dtype(s):
            entry["stats"] = {k: float(v2) for k, v2 in s.describe().to_dict().items()}
        else:
            entry["sample_values"] = [str(x) for x in s.dropna().unique()[:5]]
        info[str(col)] = entry
    return {"file_name": _STATE["file_name"], "rows_in_view": int(len(v)), "columns": info}


def filter_rows(column: str, operator: FilterOp, value: Optional[str] = None) -> dict:
    """Filter the working dataset with one fixed operator: eq, ne, gt, ge, lt, le, contains, startswith, in (comma-separated values) or notna.

    Numeric comparisons parse the value as a number. The result becomes the new working view; use
    reset_view to go back to the full dataset.
    """
    _require_df()
    v = _view()
    if column not in v.columns:
        raise ValueError(f"Unknown column {column!r}. Available: {list(map(str, v.columns))}")
    s = v[column]
    if operator == "notna":
        mask = s.notna()
    elif operator == "in":
        if value is None:
            raise ValueError("operator 'in' needs a comma-separated value")
        wanted = [x.strip() for x in value.split(",")]
        mask = s.astype(str).isin(wanted)
    elif operator in ("contains", "startswith"):
        if value is None:
            raise ValueError(f"operator {operator!r} needs a value")
        mask = s.astype(str).str.contains(str(value), case=False, na=False) if operator == "contains" else s.astype(str).str.startswith(str(value), na=False)
    else:
        try:
            numeric = pd.to_numeric(s, errors="coerce")
            target = float(value)
        except (TypeError, ValueError) as e:
            raise ValueError(f"Operator {operator!r} compares numbers, but {value!r} is not numeric for column {column!r}") from e
        mask = {"eq": numeric == target, "ne": numeric != target, "gt": numeric > target,
                "ge": numeric >= target, "lt": numeric < target, "le": numeric <= target}[operator]
    result = v[mask]
    _STATE["view"] = result
    return {"file_name": _STATE["file_name"], "filter": f"{column} {operator} {value!r}", "rows_matched": int(len(result)), "preview": result.head(_PREVIEW_ROWS).to_dict(orient="records")}


def group_aggregate(by: str, metric: Optional[str] = None, agg: AggFunc = "sum", top_n: int = 20) -> dict:
    """Aggregate the working view grouped by one column: sum, mean, count, min, max or median of a metric column (count needs no metric). Returns the largest groups by the aggregate."""
    _require_df()
    v = _view()
    if by not in v.columns:
        raise ValueError(f"Unknown group column {by!r}. Available: {list(map(str, v.columns))}")
    if agg == "count":
        grouped = v.groupby(by, dropna=False).size().rename("count")
        out = grouped.sort_values(ascending=False)
        rows = [{by: (None if pd.isna(k) else k), "count": int(n)} for k, n in out.head(top_n).items()]
        return {"file_name": _STATE["file_name"], "grouped_by": by, "agg": "count", "total_groups": int(len(out)), "rows": rows}
    if metric is None:
        raise ValueError(f"agg {agg!r} needs a metric column; only 'count' works without one")
    if metric not in v.columns:
        raise ValueError(f"Unknown metric column {metric!r}. Available: {list(map(str, v.columns))}")
    numeric = pd.to_numeric(v[metric], errors="coerce")
    tmp = v.assign(__metric=numeric)
    grouped = tmp.groupby(by, dropna=False)["__metric"].agg(agg).dropna()
    out = grouped.sort_values(ascending=False)
    rows = [{by: (None if pd.isna(k) else k), agg: round(float(n), 6)} for k, n in out.head(top_n).items()]
    return {"file_name": _STATE["file_name"], "grouped_by": by, "metric": metric, "agg": agg, "total_groups": int(len(out)), "rows": rows}


def reset_view() -> dict:
    """Clear every filter and go back to the full loaded dataset."""
    _require_df()
    _STATE["view"] = None
    return {"file_name": _STATE["file_name"], "rows": int(len(_STATE["df"]))}


def loaded_file() -> dict:
    """Return which file is currently loaded and the current row count. Use it to recall state in a new conversation."""
    if _STATE["df"] is None:
        return {"loaded": False}
    return {"loaded": True, "file_name": _STATE["file_name"], "file_id": _STATE["file_id"], "rows": int(len(_STATE["df"])), "filtered_rows": int(len(_view()))}
