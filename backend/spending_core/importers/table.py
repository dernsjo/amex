"""Reading a bank's export, CSV (whatever its dialect) or Excel, into a header and rows."""

import csv
import io
from collections import Counter
from dataclasses import dataclass
from datetime import date, datetime

from openpyxl import load_workbook

from ..errors import ImportFileError

# Swedish bank exports are UTF-8 or, from older systems, Windows-1252.
ENCODINGS = ("utf-8-sig", "cp1252")
DELIMITERS = ",;\t"
# How many rows are looked at to find the header and the delimiter.
SNIFF_ROWS = 30
XLSX_MAGIC = b"PK\x03\x04"  # an .xlsx file is a zip archive


@dataclass(frozen=True)
class Row:
    line: int  # 1-based line in the file, for error messages
    cells: list[str]


@dataclass(frozen=True)
class Table:
    header: list[str]
    rows: list[Row]  # data rows, each padded or cut to the header's width

    def column(self, name: str) -> int:
        try:
            return self.header.index(name)
        except ValueError:
            raise ImportFileError(f"Column {name!r} not found; the file has {self.header}") from None

    def values(self, name: str) -> list[str]:
        i = self.column(name)
        return [r.cells[i] for r in self.rows]


def decode(content: str | bytes) -> str:
    if isinstance(content, str):
        return content.lstrip("﻿")
    for encoding in ENCODINGS:
        try:
            return content.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ImportFileError("Could not read the file's text encoding")  # cp1252 decodes almost anything


def read_table(content: str | bytes) -> Table:
    """Read the file, find the header row, and return the rows below it.

    Lines above the header (account name, export date...) and blank lines are skipped.
    """
    is_xlsx = isinstance(content, bytes) and content.startswith(XLSX_MAGIC)
    rows = _xlsx_rows(content) if is_xlsx else _csv_rows(content)
    if not rows:
        raise ImportFileError("The file is empty")

    header_at = _header_index(rows)
    header = rows[header_at].cells
    while header and not header[-1]:  # trailing delimiters
        header = header[:-1]
    width = len(header)
    data = [Row(r.line, (r.cells + [""] * width)[:width]) for r in rows[header_at + 1 :]]
    return Table(header=header, rows=data)


def _csv_rows(content: str | bytes) -> list[Row]:
    text = decode(content)
    if not text.strip():
        return []
    reader = csv.reader(io.StringIO(text), delimiter=_sniff_delimiter(text))
    rows = []
    for cells in reader:
        cells = [c.strip() for c in cells]
        if any(cells):
            rows.append(Row(reader.line_num, cells))
    return rows


def _xlsx_rows(content: bytes) -> list[Row]:
    """The first sheet's rows, with every cell as the text a CSV export would have."""
    try:
        book = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        sheet = book.worksheets[0]
        sheet.reset_dimensions()  # don't trust the size the file claims
        rows = []
        for line, values in enumerate(sheet.iter_rows(values_only=True), start=1):
            cells = [_cell_text(v) for v in values]
            if any(cells):
                rows.append(Row(line, cells))
        book.close()
    except Exception:  # openpyxl raises many unrelated types for a damaged file
        raise ImportFileError("Could not read the Excel file") from None
    return rows


def _cell_text(value: object) -> str:
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, float):
        return f"{value:.2f}"  # money; also hides binary rounding such as 0.1 + 0.2
    return str(value).strip()


def _sniff_delimiter(text: str) -> str:
    sample = "\n".join(text.splitlines()[:SNIFF_ROWS])
    try:
        return csv.Sniffer().sniff(sample, delimiters=DELIMITERS).delimiter
    except csv.Error:
        # Fall back to whichever candidate appears most often.
        return max(DELIMITERS, key=sample.count)


def _header_index(rows: list[Row]) -> int:
    """The first row as wide as the table's most common row width, with no blank cells.

    Preamble lines are narrower than the data, so they're skipped.
    """
    head = rows[:SNIFF_ROWS]
    filled = [sum(1 for c in r.cells if c) for r in head]
    # Single-cell lines are titles; in a short statement they could outnumber the table.
    widths = Counter(n for n in filled if n > 1) or Counter(filled)
    width = max(widths, key=lambda w: (widths[w], w))
    for i, r in enumerate(head):
        if sum(1 for c in r.cells if c) >= width:
            return i
    return 0
