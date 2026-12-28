"""Importer for Handelsbanken account exports (Excel)."""

from ..errors import ImportFileError
from ..money import parse_amount
from .base import ParsedTransaction, clean_description
from .dates import parse_date
from .table import Table

BOOKED, PURCHASED, TEXT, AMOUNT = "Reskontradatum", "Transaktionsdatum", "Text", "Belopp"
REQUIRED_COLUMNS = (BOOKED, PURCHASED, TEXT, AMOUNT)


class HandelsbankenSE:
    id = "handelsbanken_se"
    name = "Handelsbanken"

    def detect(self, table: Table) -> float:
        return 1.0 if all(c in table.header for c in REQUIRED_COLUMNS) else 0.0

    def parse(self, table: Table) -> list[ParsedTransaction]:
        missing = [c for c in REQUIRED_COLUMNS if c not in table.header]
        if missing:
            raise ImportFileError(f"Not a Handelsbanken export: missing column(s) {', '.join(missing)}")
        booked_i, purchased_i, text_i, amount_i = (table.column(c) for c in REQUIRED_COLUMNS)

        transactions = []
        for row in table.rows:
            # The day of the purchase; the booking date can be days later.
            day = row.cells[purchased_i] or row.cells[booked_i]
            if not day:
                continue
            try:
                transactions.append(
                    ParsedTransaction(
                        booked_on=parse_date(day),
                        description=clean_description(row.cells[text_i]),
                        # Excel holds plain numbers; withdrawals are negative, we store spending as positive.
                        amount_minor=-parse_amount(row.cells[amount_i], "."),
                    )
                )
            except ValueError as e:
                raise ImportFileError(f"Line {row.line}: {e}") from None
        return transactions
