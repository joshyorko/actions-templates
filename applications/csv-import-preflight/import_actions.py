"""Expose CSV checks through Actions Runtime."""
import csv
from pydantic import BaseModel, Field
from actions import ActionError
from actions.mcp import tool
from preflight import SAMPLE, inspect_csv


class ImportRules(BaseModel):
    key_column: str = "order_id"
    required_columns: list[str] = Field(default_factory=lambda: ["customer"])


class ImportRequest(BaseModel):
    csv_text: str
    rules: ImportRules = Field(default_factory=ImportRules)


class RowException(BaseModel):
    line: int
    issues: list[str]


class ImportReport(BaseModel):
    rows: int
    ready: int
    rejected: int
    exceptions: list[RowException]


@tool(
    title="Check a CSV before import",
    read_only_hint=True,
    destructive_hint=False,
    idempotent_hint=True,
    open_world_hint=False,
)
def check_import(batch: ImportRequest | None = None) -> ImportReport:
    """Identify rows to repair before loading a CSV. Omit the batch for a synthetic example.

    Args:
        batch: CSV with header and optional rules specifying the unique key and required columns.

    Returns:
        Ready and rejected row counts with reasons and ending source line numbers.
    """
    batch = batch or ImportRequest(csv_text=SAMPLE)
    try:
        return ImportReport(**inspect_csv(batch.csv_text, batch.rules.key_column, batch.rules.required_columns))
    except (ValueError, csv.Error) as error:
        raise ActionError(str(error)) from error
