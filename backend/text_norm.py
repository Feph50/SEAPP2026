"""
Lightweight text normalization shared by ingestion, seeding and search (no ML imports).
"""

from __future__ import annotations

import unicodedata

NORMALIZED_SEPARATOR = "\n---NORMALIZED---\n"


def fold_text(value: str) -> str:
    """Casefolds, collapses whitespace and strips Vietnamese diacritics ("Hà Nội" -> "ha noi")."""
    normalized = unicodedata.normalize("NFD", " ".join(unicodedata.normalize("NFC", str(value)).casefold().split()))
    stripped = "".join(char for char in normalized if unicodedata.category(char) != "Mn")
    return stripped.replace("đ", "d").replace("Đ", "D")


def with_normalized_section(text: str) -> str:
    """Appends the accent-folded copy used by LIKE search; empty text stays empty."""
    if not text or not text.strip():
        return text or ""
    return f"{text}{NORMALIZED_SEPARATOR}{fold_text(text)}"
