"""Validate a bounded CSV import without storing its contents."""
import argparse
import csv
import io
from collections import Counter
from pathlib import Path

SAMPLE = """order_id,customer,region
PO-10,Alba,East
PO-11,,North
PO-10,Nova,West
PO-12,Lumen
"""


def inspect_csv(content: str, key: str, required: list[str]) -> dict:
    if len(content) > 128_000:
        raise ValueError("Use an export under 128,001 characters.")
    stream = csv.reader(io.StringIO(content.removeprefix("\ufeff"), newline=""), strict=True)
    header = next(stream, [])
    if not header or any(not h.strip() for h in header) or len(set(header)) != len(header):
        raise ValueError("Supply a header with distinct, nonblank column names.")
    for field in [key, *required]:
        if field not in header:
            raise ValueError(f"Column {field!r} is missing from the header.")
    rows = []
    counts = Counter()
    for values in stream:
        if len(rows) >= 1000:
            raise ValueError("Split the export into batches of at most 1,000 rows.")
        record = dict(zip(header, values))
        identifier = record.get(key, "").strip()
        if identifier:
            counts[identifier] += 1
        rows.append((stream.line_num, record, identifier, len(values)))
    issues = []
    for line, record, identifier, width in rows:
        reasons = []
        if width != len(header):
            reasons.append(f"Expected {len(header)} columns, found {width}")
        if identifier and counts[identifier] > 1:
            reasons.append(f"Repeated {key}")
        for field in dict.fromkeys([key, *required]):
            if not record.get(field, "").strip():
                reasons.append(f"Missing {field}")
        if reasons:
            issues.append({"line": line, "issues": reasons})
    return {"rows": len(rows), "ready": len(rows) - len(issues), "rejected": len(issues), "exceptions": issues}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description="Check an export before importing it.")
    cli.add_argument("file", nargs="?", type=Path)
    cli.add_argument("--key", default="order_id")
    cli.add_argument("--require", action="append", default=None)
    args = cli.parse_args()
    try:
        if args.file and args.file.stat().st_size > 512_000:
            cli.error("Export exceeds file size limit")
        data = args.file.read_text(encoding="utf-8-sig") if args.file else SAMPLE
        result = inspect_csv(data, args.key, ["customer"] if args.require is None else args.require)
    except (OSError, ValueError, csv.Error) as error:
        cli.error(str(error))
    print(f"{result['ready']} ready, {result['rejected']} rejected")
    for issue in result["exceptions"]:
        print(f"Line {issue['line']}: " + ", ".join(issue["issues"]))
    raise SystemExit(int(bool(result["rejected"])))
