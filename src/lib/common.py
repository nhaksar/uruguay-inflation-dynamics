"""Shared paths and parsing helpers for the data pipeline."""

from __future__ import annotations

import re
import unicodedata
import warnings
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
CONFIG = ROOT / "config"
OUTPUT = ROOT / "output"

SPANISH_MONTHS = {
    "enero": 1, "ene": 1, "febrero": 2, "feb": 2, "marzo": 3, "mar": 3, "abril": 4, "abr": 4,
    "mayo": 5, "may": 5, "junio": 6, "jun": 6, "julio": 7, "jul": 7, "agosto": 8, "ago": 8,
    "setiembre": 9, "septiembre": 9, "set": 9, "sep": 9, "sept": 9, "octubre": 10, "oct": 10,
    "noviembre": 11, "nov": 11, "diciembre": 12, "dic": 12,
}

warnings.filterwarnings("ignore", category=UserWarning, module="openpyxl")


class ParseError(RuntimeError):
    """Raised when a raw file does not have the layout a parser expects."""


def raw_path(relative: str) -> Path:
    path = RAW / relative
    if not path.exists():
        raise FileNotFoundError(f"Raw file missing: {path}. Run `make download` first.")
    return path


def read_sheet(relative: str, sheet: int | str = 0, **kwargs) -> pd.DataFrame:
    return pd.read_excel(raw_path(relative), sheet_name=sheet, header=None, **kwargs)


def normalize_text(text: str) -> str:
    """Lower-case, strip accents and punctuation, collapse spaces."""
    text = unicodedata.normalize("NFKD", str(text))
    text = "".join(char for char in text if not unicodedata.combining(char))
    text = re.sub(r"[^a-z0-9 ]", " ", text.lower())
    return re.sub(r"\s+", " ", text).strip()


def parse_month(value) -> pd.Timestamp | None:
    """Parse datetimes or labels such as 'Set-26', 'Enero 2011', 'Ene.2017' to month start."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if isinstance(value, (pd.Timestamp,)) or hasattr(value, "year"):
        stamp = pd.Timestamp(value)
        return pd.Timestamp(year=stamp.year, month=stamp.month, day=1)
    text = re.sub(r"\(\d+\)", " ", str(value))  # footnote markers such as 'Marzo 2018 (1)'
    text = normalize_text(text)
    match = re.fullmatch(r"([a-z]+)\s*(\d{2,4})", text.replace(" ", "")) or re.fullmatch(
        r"([a-z]+) (\d{2,4})", text
    )
    if not match or match.group(1) not in SPANISH_MONTHS:
        return None
    year = int(match.group(2))
    year = year + 2000 if year < 100 else year
    return pd.Timestamp(year=year, month=SPANISH_MONTHS[match.group(1)], day=1)


def parse_quarter_label(value) -> pd.Period | None:
    """Parse BCU labels such as 'I 2005', 'IV 2016*' into quarterly periods."""
    match = re.fullmatch(r"\s*(IV|III|II|I)\s+(\d{3}[\dI])\*{0,2}\s*", str(value))
    if not match:
        return None
    quarter = {"I": 1, "II": 2, "III": 3, "IV": 4}[match.group(1)]
    year = match.group(2).replace("I", "1")  # BCU base-2016 files print 2021 as '202I'
    return pd.Period(year=int(year), quarter=quarter, freq="Q")


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ParseError(message)


def monthly_index(series: pd.Series, name: str) -> pd.Series:
    """Return a float series on a month-start DatetimeIndex, checking for duplicates."""
    series = series.astype(float)
    series.index = pd.DatetimeIndex(series.index).to_period("M").to_timestamp()
    duplicated = series.index.duplicated()
    require(not duplicated.any(), f"{name}: duplicated months {series.index[duplicated].tolist()[:5]}")
    return series.sort_index().rename(name)
