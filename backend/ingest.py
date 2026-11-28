"""Read the Fingerprint KPI index without asking an LLM to count results."""

import json
import sys
from collections import Counter
from pathlib import Path

from openpyxl import load_workbook


RESULTS = ("Error", "Warning", "Uncertain", "Passed", "Info", "ToBeDone", "Skipped")


def read_kpis(path: Path) -> dict:
    source = path.open("rb")
    try:
        workbook = load_workbook(source, read_only=True, data_only=True)
    except Exception:
        source.close()
        raise
    try:
        sheet = workbook["Table of content"]
        rows = sheet.iter_rows(values_only=True)
        for header_row, header in enumerate(rows, start=1):
            if header[7] == "KPI":
                break
        else:
            raise ValueError("KPI header not found")
        if tuple(header[10:17]) != RESULTS:
            raise ValueError("Unexpected KPI result columns")

        kpis = []
        for row_number, row in enumerate(rows, start=header_row + 1):
            # The workbook uses one row per KPI; device counts are separate columns.
            if not row[7]:
                continue
            result = row[9] or "NotReported"
            if result not in (*RESULTS, "NotReported"):
                raise ValueError(f"Unknown result at row {row_number}: {result}")
            kpis.append(
                {
                    "category": row[2],
                    "group": row[3],
                    "section": row[4],
                    "name": row[7],
                    "result": result,
                    "device_results": {
                        status: int(value)
                        for status, value in zip(RESULTS, row[10:17])
                        if isinstance(value, (int, float)) and value
                    },
                    "source": {"file": path.name, "sheet": sheet.title, "row": row_number},
                }
            )
        return {
            "source_file": path.name,
            "total_kpis": len(kpis),
            "by_category": {
                category: dict(Counter(item["result"] for item in kpis if item["category"] == category))
                for category in sorted({item["category"] for item in kpis})
            },
            "kpis": kpis,
        }
    finally:
        workbook.close()
        source.close()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python -m backend.ingest <fingerprint.xlsx>")
    print(json.dumps(read_kpis(Path(sys.argv[1])), ensure_ascii=False, indent=2))
