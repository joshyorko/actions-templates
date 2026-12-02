"""Compare two USD exports using their case-sensitive payment references."""

import csv
import io
import re
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel

SAMPLE_LEDGER = """reference,amount
INV-401,120.00
INV-402,84.50
INV-403,35.00
REF-404,-12.00"""

SAMPLE_SETTLEMENT = """reference,amount
INV-401,120.00
INV-402,80.00
REF-404,-12.00
INV-405,18.00"""

MAX_ROWS = 500
MAX_INPUT_CHARS = 64000
AMOUNT = re.compile(r"[+-]?[0-9]{1,9}(?:\.[0-9]{1,2})?")


class InvalidExport(ValueError):
    """An input problem safe to describe to the caller."""


class Difference(BaseModel):
    reference: str
    kind: Literal["amount_mismatch", "missing_from_settlement", "unexpected_in_settlement"]
    ledger_cents: int | None
    settlement_cents: int | None
    difference_cents: int


class SettlementReport(BaseModel):
    status: Literal["balanced", "needs_review"]
    currency: Literal["USD"]
    matched_count: int
    ledger_total_cents: int
    settlement_total_cents: int
    difference_cents: int
    exceptions: list[Difference]


def parse_export(data: str, source: str) -> dict[str, int]:
    if len(data) > MAX_INPUT_CHARS:
        raise InvalidExport(f"{source}: export exceeds {MAX_INPUT_CHARS} characters.")
    rows = csv.reader(io.StringIO(data.removeprefix("\ufeff"), newline=""), strict=True)
    payments = {}
    try:
        if next(rows, None) != ["reference", "amount"]:
            raise InvalidExport(f"{source} line 1: expected header reference,amount.")
        for row in rows:
            if not row:
                continue
            location = f"{source} line {rows.line_num}"
            if len(row) != 2:
                raise InvalidExport(f"{location}: expected a reference and an amount.")
            reference, amount = (value.strip() for value in row)
            if not 1 <= len(reference) <= 64 or not reference.isprintable():
                raise InvalidExport(f"{location}: provide a printable 1–64 character reference.")
            if reference in payments:
                raise InvalidExport(f"{location}: duplicate reference. Supply one row per reference.")
            if len(payments) >= MAX_ROWS:
                raise InvalidExport(f"{location}: export exceeds {MAX_ROWS} references.")
            if AMOUNT.fullmatch(amount) is None:
                raise InvalidExport(f"{location}: use a signed USD amount with up to 9 whole digits and 2 decimal places.")
            payments[reference] = int(Decimal(amount) * 100)
    except csv.Error as error:
        raise InvalidExport(f"{source} line {rows.line_num}: malformed CSV. Check quoting.") from error
    return payments


def compare(ledger_csv: str, settlement_csv: str) -> SettlementReport:
    ledger = parse_export(ledger_csv, "Ledger")
    settlement = parse_export(settlement_csv, "Settlement")
    exceptions = []
    matched = 0
    for reference in sorted(ledger.keys() | settlement.keys()):
        expected = ledger.get(reference)
        actual = settlement.get(reference)
        if actual == expected:
            matched += 1
            continue
        if expected is None:
            kind = "unexpected_in_settlement"
        elif actual is None:
            kind = "missing_from_settlement"
        else:
            kind = "amount_mismatch"
        exceptions.append(Difference(reference=reference, kind=kind, ledger_cents=expected,
                                     settlement_cents=actual, difference_cents=(actual or 0) - (expected or 0)))
    ledger_total = sum(ledger.values())
    settlement_total = sum(settlement.values())
    return SettlementReport(status="needs_review" if exceptions else "balanced", currency="USD",
                            matched_count=matched, ledger_total_cents=ledger_total,
                            settlement_total_cents=settlement_total, difference_cents=settlement_total-ledger_total,
                            exceptions=exceptions)
