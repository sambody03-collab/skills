#!/usr/bin/env python3
"""Age student fee receivables and compute collection rates.

Usage:
  python scripts/fee_aging.py FEE_REGISTER.xlsx --as-of 2026-11-30 \
      [--out aging_detail.csv] [--top 10] [--show-names] [--sheet NAME]

The register needs, per student (or per student-invoice) row:
  student id, amount billed, amount paid, and a due date
  (optional: name, programme/class/level, discount/scholarship).
Column names are matched loosely ("Student ID", "Adm No", "Fees Billed",
"Amount Paid", "Due Date", "Class", ...). If there is no due date column,
pass --due-date for the whole term.

Output: buckets current / 1-30 / 31-60 / 61-90 / 90+ days overdue, by
programme, collection rate, and the top debtors (IDs only unless
--show-names: keep names out of packs circulated beyond the board).
"""
from __future__ import annotations

import argparse
import sys

import pandas as pd

from _common import find_col, ghs, parse_amount, parse_dates, read_table, text, write_table

BUCKETS = ["current", "1-30", "31-60", "61-90", "90+"]


def bucket(days: float) -> str:
    if days <= 0:
        return "current"
    if days <= 30:
        return "1-30"
    if days <= 60:
        return "31-60"
    if days <= 90:
        return "61-90"
    return "90+"


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("register")
    ap.add_argument("--as-of", required=True, help="YYYY-MM-DD")
    ap.add_argument("--due-date", help="Use this due date for every row (YYYY-MM-DD)")
    ap.add_argument("--sheet", default=0)
    ap.add_argument("--out", help="Detail output .csv/.xlsx (feed this to cash_forecast.py)")
    ap.add_argument("--top", type=int, default=10)
    ap.add_argument("--show-names", action="store_true")
    args = ap.parse_args()

    df = read_table(args.register, sheet=args.sheet).dropna(how="all")
    # Drop subtotal/total rows anywhere in the row.
    is_total = df.apply(lambda r: r.astype(str).str.fullmatch(r"(?i)\s*(grand |sub ?)?totals?:?\s*").any(), axis=1)
    df = df[~is_total]
    cols = df.columns
    c_id = find_col(cols, ["student id", "student no", "adm no", "admission no", "admission number",
                           "index no", "id", "student"])
    c_name = find_col(cols, ["name", "student name", "full name"])
    c_prog = find_col(cols, ["programme", "program", "class", "level", "grade", "form", "course"])
    c_billed = find_col(cols, ["billed", "amount billed", "fees billed", "total fees", "fees due",
                               "total billed", "fee", "fees", "amount due"])
    c_paid = find_col(cols, ["paid", "amount paid", "fees paid", "total paid", "payments"])
    c_due = find_col(cols, ["due date", "due", "deadline"])
    missing = [n for n, c in (("student id", c_id), ("billed", c_billed), ("paid", c_paid)) if not c]
    if missing or not (c_due or args.due_date):
        sys.exit(f"Missing columns {missing + ([] if c_due or args.due_date else ['due date (or --due-date)'])} "
                 f"in {list(cols)}")

    as_of = pd.Timestamp(args.as_of)
    out = pd.DataFrame({
        "student_id": text(df[c_id]),
        "name": text(df[c_name]) if c_name else "",
        "programme": text(df[c_prog]).replace("", "Unassigned") if c_prog else "All",
        "billed": df[c_billed].map(parse_amount).fillna(0.0),
        "paid": df[c_paid].map(parse_amount).fillna(0.0),
        "due_date": pd.Timestamp(args.due_date) if args.due_date else parse_dates(df[c_due]),
    })
    out = out[out.student_id != ""]
    if out.due_date.isna().any():
        print(f"Warning: {int(out.due_date.isna().sum())} rows have no readable due date; treated as current.")
    out["outstanding"] = (out.billed - out.paid).round(2)
    out["days_overdue"] = (as_of - out.due_date).dt.days.fillna(0)
    out["bucket"] = out.days_overdue.map(bucket)
    out.loc[out.outstanding <= 0, "bucket"] = "settled"

    billed, paid = out.billed.sum(), out.paid.sum()
    owed = out[out.outstanding > 0]
    credit = out[out.outstanding < 0]
    print(f"Fee receivables as of {as_of.date()} — {len(out)} rows")
    print(f"  Billed {ghs(billed)} | Collected {ghs(paid)} | Collection rate "
          f"{paid / billed:.1%}" if billed else "  Nothing billed")
    print(f"  Outstanding {ghs(owed.outstanding.sum())} from {len(owed)} students")
    if len(credit):
        print(f"  Overpaid/credit balances {ghs(-credit.outstanding.sum())} on {len(credit)} students "
              "(liability: refund or carry forward)")

    print("\nAgeing:")
    ag = owed.groupby("bucket")["outstanding"].agg(["count", "sum"]).reindex(BUCKETS).fillna(0)
    total = ag["sum"].sum() or 1
    for b, r in ag.iterrows():
        print(f"  {b:<8} {int(r['count']):>5} students  {ghs(r['sum']):>18}  {r['sum'] / total:>6.1%}")

    print("\nBy programme:")
    prog = out.groupby("programme").agg(billed=("billed", "sum"), paid=("paid", "sum"),
                                        outstanding=("outstanding", lambda s: s.clip(lower=0).sum()))
    prog["rate"] = prog.paid / prog.billed.where(prog.billed != 0)
    for p, r in prog.sort_values("rate").iterrows():
        print(f"  {p:<25} billed {ghs(r.billed):>16}  collected {r.rate:>6.1%}  owed {ghs(r.outstanding):>16}")

    print(f"\nTop {args.top} debtors:")
    for _, r in owed.nlargest(args.top, "outstanding").iterrows():
        who = f"{r.student_id} {r['name']}" if args.show_names else r.student_id
        print(f"  {who:<35} {r.programme:<15} {ghs(r.outstanding):>16}  {r.bucket}")

    if args.out:
        o = out.assign(due_date=out.due_date.dt.strftime("%Y-%m-%d"))
        if not args.show_names:
            o = o.drop(columns=["name"])
        write_table(o, args.out)
        print(f"\nWrote detail to {args.out}")


if __name__ == "__main__":
    main()
