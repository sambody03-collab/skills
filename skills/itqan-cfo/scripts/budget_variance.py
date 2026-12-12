#!/usr/bin/env python3
"""Budget vs actual by category, for a month and year to date.

Usage:
  python scripts/budget_variance.py --ledger ledger.csv --budget budget.csv \
      --month 2026-11 --fy-start 2026-01 [--pct 0.10 --abs 5000] [--out variance.csv]

ledger: standard ledger (date, amount signed, category), e.g. from
  normalize_bank.py or a GL export mapped to those columns.
budget: columns category, month (YYYY-MM), amount (positive), and optional
  type (income/expense). Without type, a category is income if its budget
  or actual total is money in. A wide budget (one column per month, headed
  YYYY-MM or 'Jan'..'Dec') is also accepted.
Favourable = more income or less spending than budget. Material variances
(both over pct and over abs) are flagged.
"""
from __future__ import annotations

import argparse
import calendar

import pandas as pd

from _common import find_col, ghs, parse_amount, parse_dates, read_table, write_table

MONTHS = {m.lower(): i for i, m in enumerate(calendar.month_abbr) if m}


def tidy_budget(b: pd.DataFrame, fy_start: pd.Period) -> pd.DataFrame:
    b.columns = [str(c).strip() for c in b.columns]
    c_cat = find_col(b.columns, ["category", "line", "account", "item"])
    c_month = find_col(b.columns, ["month", "period"])
    c_type = find_col(b.columns, ["type"])
    if c_month:
        c_amt = find_col(b.columns, ["amount", "budget", "value"])
        out = pd.DataFrame({"category": b[c_cat], "month": pd.PeriodIndex(b[c_month].astype(str), freq="M"),
                            "budget": b[c_amt].map(parse_amount).fillna(0).abs()})
    else:  # wide
        recs = []
        for col in b.columns:
            key = col.lower()[:3]
            if col[:4].isdigit():
                per = pd.Period(col[:7], freq="M")
            elif key in MONTHS:
                m = MONTHS[key]
                year = fy_start.year if m >= fy_start.month else fy_start.year + 1
                per = pd.Period(year=year, month=m, freq="M")
            else:
                continue
            for cat, v in zip(b[c_cat], b[col]):
                recs.append((cat, per, abs(parse_amount(v) or 0)))
        out = pd.DataFrame(recs, columns=["category", "month", "budget"])
    out["type"] = b[c_type].str.lower().reindex(out.index) if c_type and c_month else None
    return out.dropna(subset=["category"])


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ledger", required=True)
    ap.add_argument("--budget", required=True)
    ap.add_argument("--month", required=True, help="YYYY-MM")
    ap.add_argument("--fy-start", required=True, help="First month of the financial year, YYYY-MM")
    ap.add_argument("--pct", type=float, default=0.10)
    ap.add_argument("--abs", dest="abs_", type=float, default=5000)
    ap.add_argument("--out")
    args = ap.parse_args()

    month, fy = pd.Period(args.month, freq="M"), pd.Period(args.fy_start, freq="M")
    led = read_table(args.ledger)
    led["date"] = parse_dates(led["date"])
    led["amount"] = led["amount"].map(parse_amount).fillna(0)
    led["month"] = led.date.dt.to_period("M")
    led["category"] = led["category"].fillna("Uncategorised")
    led = led[~led.category.str.contains("transfer", case=False)]
    bud = tidy_budget(read_table(args.budget), fy)

    def frame(lo: pd.Period, hi: pd.Period) -> pd.DataFrame:
        a = led[(led.month >= lo) & (led.month <= hi)].groupby("category")["amount"].sum()
        bb = bud[(bud.month >= lo) & (bud.month <= hi)]
        b = bb.groupby("category")["budget"].sum()
        types = bb.dropna(subset=["type"]).groupby("category")["type"].first() if bb["type"].notna().any() \
            else pd.Series(dtype=str)
        df = pd.DataFrame({"actual_signed": a, "budget": b}).fillna(0)
        df["type"] = [types.get(c) or ("income" if s > 0 else "expense")
                      for c, s in zip(df.index, df.actual_signed)]
        df["actual"] = df.actual_signed.abs()
        sign = df.type.map({"income": 1, "expense": -1})
        df["variance"] = (df.actual - df.budget) * sign + 0.0  # + favourable
        df["variance_pct"] = (df.actual - df.budget) / df.budget.where(df.budget != 0)
        df["material"] = (df.variance_pct.abs().fillna(1) >= args.pct) & ((df.actual - df.budget).abs() >= args.abs_)
        return df.drop(columns="actual_signed")

    results = []
    for label, lo in (("Month " + str(month), month), ("YTD to " + str(month), fy)):
        df = frame(lo, month)
        print(f"\n== {label}")
        for typ in ("income", "expense"):
            part = df[df.type == typ].sort_values("variance")
            if part.empty:
                continue
            print(f"  {typ.upper():<40} {'actual':>15} {'budget':>15} {'variance':>15}")
            for cat, r in part.iterrows():
                pct = f"{r.variance_pct:+.0%}" if pd.notna(r.variance_pct) else "unbudgeted"
                flag = "  <<" if r.material else ""
                print(f"  {cat:<40} {r.actual:>15,.0f} {r.budget:>15,.0f} {r.variance:>+15,.0f} {pct:>10}{flag}")
            print(f"  {'Total ' + typ:<40} {part.actual.sum():>15,.0f} {part.budget.sum():>15,.0f} "
                  f"{part.variance.sum():>+15,.0f}")
        inc, exp = df[df.type == "income"], df[df.type == "expense"]
        surplus_a = inc.actual.sum() - exp.actual.sum()
        surplus_b = inc.budget.sum() - exp.budget.sum()
        print(f"  Surplus/(deficit): actual {ghs(surplus_a)} vs budget {ghs(surplus_b)}")
        unc = df.loc[df.index.str.contains("uncategorised|check", case=False)]
        if len(unc):
            print(f"  Note: {ghs(unc.actual.sum())} sits in uncategorised/check lines; classify before reporting.")
        results.append(df.assign(period=label).reset_index(names="category"))
    print("\n(+ variance = favourable; << = material)")
    if args.out:
        write_table(pd.concat(results), args.out)
        print(f"Wrote {args.out}")


if __name__ == "__main__":
    main()
