import io
from datetime import date, datetime

import pytest
from openpyxl import Workbook

from spending_core import ImportFileError, importer_for, read_table, resolve

HEADER = ["Reskontradatum", "Transaktionsdatum", "Text", "Belopp"]


def statement(*rows) -> bytes:
    """Made-up data laid out like Handelsbanken's export."""
    book = Workbook()
    for row in [
        ["Handelsbanken"],
        ["2025-08-01, 12:00"],
        ["Testkonto 000 000 000"],
        ["Kontoform: Allkonto", "Clearingnummer: 0000", "Saldo: 100.00"],
        ["Period: 2025-07-01 - 2025-07-31", "Transaktionstyp: Alla", "Belopp: Alla"],
        HEADER,
        *rows,
    ]:
        book.active.append(row)
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def parse(content: bytes):
    table = read_table(content)
    resolution = resolve(table)
    assert (resolution.source, resolution.config.importer) == ("detected", "handelsbanken_se")
    return importer_for(resolution.config).parse(table)


def test_reads_withdrawals_as_spending_on_the_purchase_date():
    result = parse(statement(
        ["2025-07-04", "2025-07-02", "ICA  NARA", -262.71],
        ["2025-07-03", "2025-07-03", "Insättning", 1000],
        ["2025-07-05", None, "Autogiro", -99],
    ))
    assert [(t.booked_on, t.description, t.amount_minor) for t in result] == [
        (date(2025, 7, 2), "ICA NARA", 26271),
        (date(2025, 7, 3), "Insättning", -100000),
        (date(2025, 7, 5), "Autogiro", 9900),
    ]


def test_a_statement_with_one_transaction_finds_the_header():
    assert [t.amount_minor for t in parse(statement(["2025-07-02", "2025-07-02", "KAFFE", -45]))] == [4500]


def test_excel_date_cells_are_read():
    day = datetime(2025, 7, 2)
    assert parse(statement([day, day, "KAFFE", -45]))[0].booked_on == date(2025, 7, 2)


def test_a_damaged_excel_file_is_reported():
    with pytest.raises(ImportFileError, match="Excel"):
        read_table(b"PK\x03\x04 not really a workbook")
