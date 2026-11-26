"""TÜİK SDMX CSV exports (veri tarayıcısı → CSV, "İkisi birden", ';').

Each column comes as a code column and a label column (REF_AREA / "Coğrafi Kapsam"). Numbers use a decimal comma and
no thousands separator ("2595165873,08113"). Provinces are NUTS-3 codes (TR100) with their Turkish name as label;
the plate code comes from the name (pipeline/core/provinces.py), so no code list is needed.
"""

from __future__ import annotations

import csv
from pathlib import Path

from .provinces import plate_for


def read(path: Path) -> list[dict[str, str]]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=";"))


def number(s: str | None) -> float | None:
    s = (s or "").strip()
    return float(s.replace(",", ".")) if s else None


def plate_of(code: str, label: str) -> str | None:
    """Plate code for a NUTS-3 row; None for the national ("TR") or total ("_T") rows."""
    if code in ("TR", "_T") or not code.startswith("TR") or len(code) != 5:
        return None
    return plate_for(label)


def as_int(x: float | None) -> int | None:
    return None if x is None else int(round(x))
