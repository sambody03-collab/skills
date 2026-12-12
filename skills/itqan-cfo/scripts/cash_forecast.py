#!/usr/bin/env python3
"""13-week (or N-week) cash forecast for ITQAN.

Usage:
  python scripts/cash_forecast.py --opening 85000 --start 2026-12-14 \
      --config config.json [--items known_items.csv] [--aging aging_detail.csv] \
      [--weeks 13] [--buffer 60000] [--out forecast.csv]

Sources of cash movements:
  * config.json "recurring": monthly items {name, amount (signed), day_of_month}
    e.g. net salaries on the 25th, SSNIT on the 14th, PAYE on the 15th.
  * --items CSV: one-off or scheduled items with columns date, description,
    amount (signed: + in, - out) and optional probability (0-1, default 1).
    Use it for next term's fee receipts, capex, loan drawdowns, grants.
  * --aging: detail file from fee_aging.py. Outstanding fees are weighted by
    config "collection_probability_by_bucket" and spread evenly over the first
    "arrears_collection_weeks" weeks.
Weeks start on --start (use a Monday). Flags every week whose closing cash is
below the buffer (--buffer, else config minimum_cash_buffer).
"""
from __future__ import annotations

import argparse

import pandas as pd

from _common import ghs, load_config, parse_amount, parse_dates, read_table, write_table


def month_days(start: pd.Timestamp, end: pd.Timestamp, day: int):
    """Every date with the given day-of-month in [start, end); clamps to month end."""
    m = pd.Timestamp(start.year, start.month, 1)
    while m < end:
        d = m + pd.offsets.MonthEnd(0)
        d = pd.Timestamp(m.year, m.month, min(day, d.day))
        if start <= d < end:
            yield d
        m += pd.offsets.MonthBegin(1)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--opening", type=float, required=True, help="Free (unrestricted) cash today, GHS")
    ap.add_argument("--start", required=True, help="First day of week 1, YYYY-MM-DD")
    ap.add_argument("--weeks", type=int, default=13)
    ap.add_argument("--config")
    ap.add_argument("--items")
    ap.add_argument("--aging")
    ap.add_argument("--buffer", type=float)
    ap.add_argument("--out")
    args = ap.parse_args()

    cfg = load_config(args.config)
    start = pd.Timestamp(args.start)
    end = start + pd.Timedelta(weeks=args.weeks)
    buffer = args.buffer if args.buffer is not None else float(cfg.get("minimum_cash_buffer", 0))
    flows = []  # (date, line, amount)

    for item in cfg.get("recurring", []):
        amt = float(item.get("amount", 0))
        if amt == 0:
            continue
        for d in month_days(start, end, int(item["day_of_month"])):
            flows.append((d, item["name"], amt))

    if args.items:
        it = read_table(args.items)
        it.columns = [c.strip().lower() for c in it.columns]
        dates = parse_dates(it["date"])
        prob = it["probability"].map(parse_amount).fillna(1.0) if "probability" in it else 1.0
        amounts = it["amount"].map(parse_amount).fillna(0) * prob
        for d, desc, a in zip(dates, it["description"], amounts):
            if pd.notna(d) and start <= d < end and a:
                flows.append((d, str(desc), float(a)))

    if args.aging:
        ag = read_table(args.aging)
        ag["outstanding"] = ag["outstanding"].map(parse_amount).fillna(0)
        probs = cfg.get("collection_probability_by_bucket", {})
        n = max(1, min(int(cfg.get("arrears_collection_weeks", 8)), args.weeks))
        expected = sum(float(probs.get(b, 0)) * v for b, v in
                       ag[ag.outstanding > 0].groupby("bucket")["outstanding"].sum().items())
        for w in range(n):
            flows.append((start + pd.Timedelta(weeks=w), "Fee arrears collections (expected)", expected / n))
        print(f"Expected arrears collections: {ghs(expected)} over {n} weeks "
              f"(of {ghs(ag.outstanding.clip(lower=0).sum())} outstanding)")

    fl = pd.DataFrame(flows, columns=["date", "line", "amount"])
    fl["week"] = ((fl.date - start).dt.days // 7 + 1).astype(int) if len(fl) else []
    week_starts = [start + pd.Timedelta(weeks=w) for w in range(args.weeks)]

    rows, bal = [], args.opening
    for w, ws in enumerate(week_starts, 1):
        wk = fl[fl.week == w] if len(fl) else fl
        inflow = wk.amount[wk.amount > 0].sum()
        outflow = wk.amount[wk.amount < 0].sum()
        opening, bal = bal, bal + inflow + outflow
        rows.append({"week": w, "week_start": ws.strftime("%Y-%m-%d"), "opening": round(opening, 2),
                     "inflows": round(inflow, 2), "outflows": round(outflow, 2),
                     "closing": round(bal, 2), "buffer": buffer,
                     "headroom": round(bal - buffer, 2), "below_buffer": bal < buffer})
    table = pd.DataFrame(rows)

    print(f"\nCash forecast from {start.date()} ({args.weeks} weeks), opening {ghs(args.opening)}, "
          f"buffer {ghs(buffer)}")
    print(f"{'wk':>3} {'week of':<11} {'in':>14} {'out':>14} {'closing':>15} {'headroom':>15}")
    for r in rows:
        flag = "  << BELOW BUFFER" if r["below_buffer"] else ""
        print(f"{r['week']:>3} {r['week_start']:<11} {r['inflows']:>14,.0f} {r['outflows']:>14,.0f} "
              f"{r['closing']:>15,.0f} {r['headroom']:>15,.0f}{flag}")
    low = table.loc[table.closing.idxmin()]
    print(f"\nLowest point: week {low.week} ({low.week_start}) at {ghs(low.closing)}")
    if table.below_buffer.any():
        gap = buffer - table.closing.min()
        print(f"Shortfall vs buffer: {ghs(gap)}. Options: chase arrears, bring forward next-term "
              "fee deadline/discount for early payment, defer capex or supplier payments, "
              "arrange an overdraft before the week it is needed.")
    if args.out:
        write_table(table, args.out)
        detail = args.out.rsplit(".", 1)[0] + "_lines.csv"
        if len(fl):
            write_table(fl.sort_values("date").assign(date=fl.date.dt.strftime("%Y-%m-%d")), detail)
        print(f"Wrote {args.out}" + (f" and {detail}" if len(fl) else ""))


if __name__ == "__main__":
    main()
