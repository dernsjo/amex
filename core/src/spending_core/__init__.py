"""Domain logic used by the API.

Nothing in this package may import FastAPI, SQLAlchemy or pandas.
Amounts are always integer minor units (öre) to avoid float rounding.
"""

from .categorize import (
    DEFAULT_CATEGORIES,
    FALLBACK_CATEGORY,
    Categorizer,
    Rule,
    categorize,
    normalize_text,
)
from .dedupe import dedupe_hashes, normalize_description
from .errors import ImportFileError
from .importers import (
    BUILTIN_IMPORTERS,
    CsvMapping,
    ImportConfig,
    Importer,
    ParsedTransaction,
    Table,
    importer_for,
    read_table,
    resolve,
)
from .money import parse_amount, to_minor
from .settlement import (
    Allocation,
    Line,
    Settlement,
    Transfer,
    settle,
    settle_by_category,
    settle_up,
)

__all__ = [
    "Allocation",
    "BUILTIN_IMPORTERS",
    "Categorizer",
    "CsvMapping",
    "DEFAULT_CATEGORIES",
    "FALLBACK_CATEGORY",
    "ImportConfig",
    "ImportFileError",
    "Importer",
    "Line",
    "ParsedTransaction",
    "Rule",
    "Settlement",
    "Table",
    "Transfer",
    "categorize",
    "dedupe_hashes",
    "importer_for",
    "normalize_description",
    "normalize_text",
    "parse_amount",
    "read_table",
    "resolve",
    "settle",
    "settle_by_category",
    "settle_up",
    "to_minor",
]
