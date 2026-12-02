"""Expose one comparison through the Runtime and its MCP Apps view."""

import html
from pathlib import Path

from actions import ActionError
from actions.mcp import resource, tool
from reconciliation import SAMPLE_LEDGER, SAMPLE_SETTLEMENT, InvalidExport, SettlementReport, compare

VIEW = "ui://settlement-check/report.html"


@tool(
    title="Compare a ledger with a settlement",
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=False,
    meta={"ui": {"resourceUri": VIEW, "visibility": ["model", "app"]}},
)
def reconcile_settlement(
    ledger_csv: str | None = None,
    settlement_csv: str | None = None,
) -> SettlementReport:
    """Find missing, unexpected and mismatched USD payments by reference. Omit both inputs for a synthetic example.

    Args:
        ledger_csv: Expected payments with header reference,amount. Use one signed USD amount per unique reference.
        settlement_csv: Actual payments with the same header. Send both exports when comparing your own payments.

    Returns:
        Totals, exact match count and sorted exceptions. Difference is settlement minus ledger, in integer cents.
    """
    if ledger_csv is None and settlement_csv is None:
        return compare(SAMPLE_LEDGER, SAMPLE_SETTLEMENT)
    if ledger_csv is None or settlement_csv is None:
        raise ActionError("Supply both ledger_csv and settlement_csv, or omit both to use the synthetic example.")
    try:
        return compare(ledger_csv, settlement_csv)
    except InvalidExport as error:
        raise ActionError(str(error)) from error


@resource(VIEW, mime_type="text/html;profile=mcp-app", meta={"ui": {"csp": {}}})
def settlement_view() -> str:
    """Open the settlement comparison form and exception table."""
    page = Path(__file__).with_name("report.html").read_text(encoding="utf-8")
    return page.replace("{{SAMPLE_LEDGER}}", html.escape(SAMPLE_LEDGER)).replace(
        "{{SAMPLE_SETTLEMENT}}", html.escape(SAMPLE_SETTLEMENT)
    )
