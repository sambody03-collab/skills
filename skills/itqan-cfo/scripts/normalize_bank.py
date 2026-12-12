#!/usr/bin/env python3
"""Normalise bank / mobile-money statements into ITQAN's standard ledger and
categorise each line.

Usage:
  python scripts/normalize_bank.py STATEMENT [STATEMENT ...] --account "GCB Main" \
      --out ledger.csv [--rules assets/categories.csv] [--monthfirst]

Handles CSV/TSV/XLSX with preamble rows, Debit/Credit or signed Amount
columns, 'GHS 1,200.00', '(300)', '250 DR', and day-first dates.
Prints a summary: totals, category breakdown, balance-continuity check,
possible duplicates and the most common uncategorised narrations.
"""
from __future__ import annotations

import argparse
import re
import sys

import pandas as pd

from _common import (DEFAULT_RULES, find_col, ghs, parse_amount, parse_dates,
                     read_table, text, write_table)

DATE = ["transaction date", "trans date", "txn date", "posting date", "post date",
        "date", "value date"]
DESC = ["description", "narration", "transaction details", "details", "particulars",
        "remarks", "memo", "narrative"]
DEBIT = ["debit", "debits", "withdrawal", "withdrawals", "dr", "money out", "paid out",
         "debit amount"]
CREDIT = ["credit", "credits", "deposit", "deposits", "cr", "money in", "paid in",
          "credit amount"]
AMOUNT = ["amount", "transaction amount", "amt"]
BALANCE = ["balance", "running balance", "closing balance", "available balance"]
REF = ["reference", "ref", "ref no", "cheque no", "cheque number", "transaction id",
       "trans id", "id"]


def locate_header(raw: pd.DataFrame) -> int:
    """Index of the first row that looks like a header (has a date and a description/amount word)."""
    for i in range(min(len(raw), 40)):
        cells = [str(c).lower() for c in raw.iloc[i].tolist()]
        joined = " | ".join(cells)
        if "date" in joined and any(w in joined for w in
                                    ("narration", "description", "details", "particulars",
                                     "debit", "credit", "amount")):
            return i
    return 0


def load_statement(path: str, dayfirst: bool) -> pd.DataFrame:
    raw = read_table(path, header=None)
    h = locate_header(raw)
    df = raw.iloc[h + 1:].copy()
    df.columns = [str(c).strip() if pd.notna(c) else "" for c in raw.iloc[h].tolist()]
    df = df.loc[:, [c for c in df.columns if c and c.lower() not in ("nan", "<na>")]]

    cols = df.columns
    c_date, c_desc = find_col(cols, DATE), find_col(cols, DESC)
    c_debit, c_credit = find_col(cols, DEBIT), find_col(cols, CREDIT)
    c_amt, c_bal, c_ref = find_col(cols, AMOUNT), find_col(cols, BALANCE), find_col(cols, REF)
    if not c_date or not (c_amt or c_debit or c_credit):
        sys.exit(f"{path}: could not find date/amount columns in {list(cols)}. "
                 "Rename the headers or convert the file first.")

    out = pd.DataFrame()
    out["date"] = parse_dates(df[c_date], dayfirst=dayfirst)
    out["description"] = text(df[c_desc]) if c_desc else ""
    if c_debit or c_credit:
        dr = df[c_debit].map(parse_amount).fillna(0).abs() if c_debit else 0
        cr = df[c_credit].map(parse_amount).fillna(0).abs() if c_credit else 0
        out["amount"] = cr - dr
    else:
        out["amount"] = df[c_amt].map(parse_amount)
    out["balance"] = df[c_bal].map(parse_amount) if c_bal else None
    out["reference"] = text(df[c_ref]) if c_ref and c_ref != c_desc else ""
    out["source_file"] = path
    # Drop opening/closing/total rows and blanks.
    keep = out["date"].notna() & out["amount"].notna() & (out["amount"] != 0)
    keep &= ~out["description"].str.contains(r"^(?:opening|closing|brought|carried|total)",
                                             case=False, regex=True)
    return out[keep].reset_index(drop=True)


def load_rules(path) -> list[tuple[re.Pattern, str, str]]:
    rules = pd.read_csv(path, comment="#", dtype=str, keep_default_na=False)
    return [(re.compile(r.pattern, re.IGNORECASE), r.category, (r.direction or "any").strip())
            for r in rules.itertuples() if r.pattern.strip()]


def categorise(desc: str, amount: float, rules) -> str:
    for pat, cat, direction in rules:
        if direction == "in" and amount < 0 or direction == "out" and amount > 0:
            continue
        if pat.search(desc):
            return cat
    return "Uncategorised"


def balance_check(df: pd.DataFrame) -> list[str]:
    """Each row's balance should equal the previous balance + amount."""
    issues = []
    b = df["balance"]
    if b.isna().all():
        return ["No balance column: check totals against the statement's closing balance by hand."]
    # Statements may run newest-first; test both orders.
    for order, frame in (("oldest-first", df), ("newest-first", df.iloc[::-1])):
        prev = frame["balance"].shift(1)
        diff = (prev + frame["amount"] - frame["balance"]).abs()
        bad = frame[(diff > 0.01) & prev.notna()]
        if len(bad) <= max(1, len(frame) // 20):
            for _, r in bad.iterrows():
                issues.append(f"Balance break at {r.date.date()} '{r.description[:40]}' "
                              f"(missing rows or a typo?)")
            return issues or [f"Running balance checks out ({order})."]
    return ["Running balance does not reconcile in either order: rows are missing or the "
            "file mixes accounts."]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("statements", nargs="+")
    ap.add_argument("--account", required=True, help="Account nickname from the ITQAN profile")
    ap.add_argument("--out", required=True, help="Output ledger .csv or .xlsx")
    ap.add_argument("--rules", default=str(DEFAULT_RULES))
    ap.add_argument("--monthfirst", action="store_true", help="Dates are mm/dd/yyyy")
    args = ap.parse_args()

    rules = load_rules(args.rules)
    frames = []
    for path in args.statements:
        df = load_statement(path, dayfirst=not args.monthfirst)
        print(f"\n== {path}: {len(df)} transactions, {df.date.min().date()} to {df.date.max().date()}")
        for line in balance_check(df):
            print("  " + line)
        frames.append(df)
    led = pd.concat(frames, ignore_index=True)
    led["category"] = [categorise(d, a, rules) for d, a in zip(led.description, led.amount)]
    led["account"] = args.account
    led = led.sort_values(["date"], kind="stable")

    dup_mask = led.duplicated(["date", "amount", "description"], keep=False)
    out = led.assign(date=led.date.dt.strftime("%Y-%m-%d"), possible_duplicate=dup_mask)[
        ["date", "description", "amount", "category", "account", "reference", "balance",
         "source_file", "possible_duplicate"]]
    write_table(out, args.out)

    inflow, outflow = led.amount[led.amount > 0].sum(), led.amount[led.amount < 0].sum()
    print(f"\nTotal in {ghs(inflow)} | out {ghs(outflow)} | net {ghs(inflow + outflow)}")
    print("\nBy category:")
    summary = led.groupby("category")["amount"].agg(["count", "sum"]).sort_values("sum")
    for cat, r in summary.iterrows():
        print(f"  {cat:<45} {int(r['count']):>5}  {ghs(r['sum']):>18}")
    unc = led[led.category == "Uncategorised"]
    if len(unc):
        print(f"\n{len(unc)} uncategorised lines ({ghs(unc.amount.sum())}). Most common narrations:")
        for d, n in unc.description.str[:50].value_counts().head(10).items():
            print(f"  {n:>3}x {d}")
        print("Add rules for these to categories.csv.")
    if dup_mask.any():
        print(f"\n{int(dup_mask.sum())} lines share date, amount and narration: check for duplicates "
              "(or overlapping statement files).")
    print(f"\nWrote {len(out)} rows to {args.out}")


if __name__ == "__main__":
    main()
