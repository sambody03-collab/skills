"""Shared helpers for the ITQAN CFO scripts (pandas only)."""
from __future__ import annotations

import csv
import io
import json
import re
from pathlib import Path

import pandas as pd

SKILL_DIR = Path(__file__).resolve().parent.parent
DEFAULT_RULES = SKILL_DIR / "assets" / "categories.csv"
DEFAULT_CONFIG = SKILL_DIR / "assets" / "config.example.json"


def read_table(path: str | Path, header="infer", sheet=0) -> pd.DataFrame:
    """Read CSV/TSV/XLSX into a DataFrame of strings."""
    p = Path(path)
    suffix = p.suffix.lower()
    if suffix in (".xlsx", ".xlsm", ".xls"):
        if isinstance(sheet, str) and sheet.isdigit():
            sheet = int(sheet)
        return pd.read_excel(p, header=0 if header == "infer" else header, sheet_name=sheet, dtype=str)
    with open(p, newline="", encoding="utf-8-sig", errors="replace") as f:
        text = f.read()
    if suffix == ".tsv":
        delim = "\t"
    else:
        try:
            delim = csv.Sniffer().sniff(text[-20000:], delimiters=",;\t|").delimiter
        except csv.Error:
            delim = ","
    rows = [r for r in csv.reader(io.StringIO(text), delimiter=delim) if any(c.strip() for c in r)]
    width = max((len(r) for r in rows), default=0)
    rows = [r + [""] * (width - len(r)) for r in rows]
    df = pd.DataFrame(rows, dtype=str).replace("", pd.NA)
    if header == "infer" and len(df):
        df.columns = [str(c).strip() if pd.notna(c) else f"col{i}" for i, c in enumerate(df.iloc[0])]
        df = df.iloc[1:].reset_index(drop=True)
    return df


_AMOUNT_JUNK = re.compile(r"(GH[S₵C]?|₵|GHC|cedis?|\s|,)", re.IGNORECASE)


def parse_amount(value) -> float | None:
    """'GHS 1,200.50' -> 1200.5; '(300)' -> -300; '250.00 DR' -> -250; blanks -> None."""
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    s = str(value).strip()
    if s in ("", "-", "nan", "None"):
        return None
    sign = 1
    if s.startswith("(") and s.endswith(")"):
        sign, s = -1, s[1:-1]
    up = s.upper()
    if up.endswith("DR"):
        sign, s = -1, s[:-2]
    elif up.endswith("CR"):
        s = s[:-2]
    s = _AMOUNT_JUNK.sub("", s)
    if s.startswith("-"):
        sign, s = -sign, s[1:]
    try:
        return sign * float(s)
    except ValueError:
        return None


def parse_dates(series: pd.Series, dayfirst: bool = True) -> pd.Series:
    """Parse dates, preferring ISO, then day-first (Ghanaian convention)."""
    s = series.astype(str).str.strip()
    iso = pd.to_datetime(s, format="%Y-%m-%d", errors="coerce")
    rest = pd.to_datetime(s.where(iso.isna()), dayfirst=dayfirst, errors="coerce",
                          format="mixed")
    return iso.fillna(rest)


def text(series: pd.Series) -> pd.Series:
    """Strings with missing values as '' (pandas 3 keeps NaN through astype(str))."""
    return series.fillna("").astype(str).str.strip()


def find_col(columns, candidates) -> str | None:
    """Return the first column whose normalised name matches a candidate
    exactly, else one that starts with a candidate."""
    norm = {c: re.sub(r"[^a-z0-9 ]", "", str(c).lower()).strip() for c in columns}
    for cand in candidates:
        for c, n in norm.items():
            if n == cand:
                return c
    for cand in candidates:
        for c, n in norm.items():
            if n.startswith(cand):
                return c
    return None


def load_config(path: str | None) -> dict:
    with open(path or DEFAULT_CONFIG, encoding="utf-8") as f:
        return json.load(f)


def ghs(x: float) -> str:
    return f"GHS {x:,.2f}" if x >= 0 else f"-GHS {abs(x):,.2f}"


def write_table(df: pd.DataFrame, path: str | Path) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    if p.suffix.lower() in (".xlsx", ".xlsm"):
        df.to_excel(p, index=False)
    else:
        df.to_csv(p, index=False)
