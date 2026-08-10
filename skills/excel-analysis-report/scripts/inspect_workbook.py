"""Read one .xlsx without changing it and emit a compact inspection JSON."""
from __future__ import annotations

import json
import sys
from pathlib import Path


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: inspect_workbook.py INPUT.xlsx OUTPUT.json", file=sys.stderr)
        return 2
    source = Path(sys.argv[1]).resolve()
    output = Path(sys.argv[2]).resolve()
    if source.suffix.lower() != ".xlsx":
        print("input must be one .xlsx file", file=sys.stderr)
        return 2
    try:
        from openpyxl import load_workbook
    except ImportError as exc:
        print(f"openpyxl is required for the read-only fallback: {exc}", file=sys.stderr)
        return 3

    wb = load_workbook(source, read_only=True, data_only=False)
    sheets = []
    for ws in wb.worksheets:
        rows = ws.iter_rows(values_only=True)
        sample = []
        for _ in range(6):
            try:
                sample.append(list(next(rows)))
            except StopIteration:
                break
        nonempty = 0
        formulas = 0
        for row in ws.iter_rows(values_only=False):
            for cell in row:
                if cell.value not in (None, ""):
                    nonempty += 1
                if isinstance(cell.value, str) and cell.value.startswith("="):
                    formulas += 1
        headers = [str(v).strip() if v is not None else "" for v in (sample[0] if sample else [])]
        sheets.append({
            "name": ws.title,
            "rows": ws.max_row,
            "columns": ws.max_column,
            "headers": headers,
            "sample_rows": sample[1:],
            "nonempty_cells": nonempty,
            "formula_cells": formulas,
        })
    wb.close()
    result = {
        "source": {"path": str(source), "name": source.name, "size_bytes": source.stat().st_size},
        "parser": "openpyxl-read-only-fallback",
        "sheet_count": len(sheets),
        "sheets": sheets,
        "warnings": ["Sample rows are for orientation only; calculations must use explicit subdatasets."],
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
