# Report formats

## Monthly CFO pack (management accounts)
Inputs: trial balance or normalised ledger, budget, fee register, bank
balances. Steps:
1. Reconcile bank balances (ledger vs statements); list reconciling items.
2. Run `scripts/budget_variance.py` for the month and year to date.
3. Run `scripts/fee_aging.py` for the current term.
4. Run `scripts/cash_forecast.py` for the next 13 weeks.
5. Write the pack:

```
ITQAN — CFO pack, <Month YYYY>
1. Headlines (3–5 bullets) and decisions needed
2. Cash: balance by account, free vs restricted, 13-week forecast chart,
   lowest week and buffer breach (if any)
3. Income & expenditure: month and YTD vs budget, material variances
   with reasons
4. Fees: billed, collected, collection rate by programme, arrears ageing,
   top 10 arrears (IDs, not names, if the pack goes wider than the board)
5. Payroll & statutory: payroll cost, SSNIT/PAYE/WHT paid on time? (Y/N)
6. Risks & control issues
7. Appendix: assumptions, data sources, reconciliation
```

## Board / proprietor pack (termly)
Same as the CFO pack, but: one-page summary, term vs last year, KPIs table
from `education-finance.md`, and any approvals sought with a decision memo
each.

## 13-week cash forecast
Weekly columns, rows: opening cash; inflows (fees current term, arrears,
other income, grants); outflows (payroll, SSNIT, PAYE, WHT, suppliers,
rent, loan repayments, capex); closing cash; minimum buffer; headroom.
Highlight any week where closing cash < buffer, and say what to do
(accelerate collections, defer capex, arrange overdraft) with amounts.
