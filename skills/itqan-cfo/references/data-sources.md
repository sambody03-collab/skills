# Finding and reading ITQAN's financial data

Never guess a number. If a source is unavailable, name the file you need.

## 1. Synology Drive
ITQAN keeps files on a Synology NAS. Reach them, in order of preference:
1. **Synced folder** (Synology Drive Client): a normal local folder, e.g.
   `~/SynologyDrive/Finance`. Read it like any directory.
2. **Files the user uploads or attaches** from the NAS.
3. **WebDAV / File Station** only if the user gives a URL and their own
   credentials; never store credentials in files or print them.

Suggested folder layout (offer to set it up if none exists):
```
Finance/
  00-Profile/            itqan-profile.md copy, approvals, signatories
  01-Bank/<account>/<YYYY-MM>.csv|pdf
  02-Fees/fee-register-<term>.xlsx
  03-Payroll/<YYYY-MM>/payroll.xlsx, SSNIT, PAYE returns
  04-Budget/budget-<FY>.xlsx
  05-Accounting-exports/<YYYY-MM>/trial-balance.csv, GL.csv
  06-Reports/<YYYY-MM>/CFO-pack.xlsx|pdf
  07-Tax/<year>/
```

## 2. Excel / Google Sheets
- `.xlsx`: read with pandas/openpyxl (see the `xlsx` skill). Check every tab;
  bursary sheets often hide arrears on a second tab.
- Google Sheets: use the Google Sheets connector if it's connected; otherwise
  ask the user to download as `.xlsx`.
- Watch for: merged header rows, totals rows inside data, amounts typed as
  text ("1,200.00", "GH₵ 50"), dates in `dd/mm/yyyy` (Ghanaian convention —
  always parse day-first).

## 3. Accounting software
Ask for these exports for the period (CSV or XLSX):
- Trial balance (period end) — the anchor for management accounts.
- General ledger detail — for drilling into variances.
- Aged receivables (students) and aged payables (suppliers).
- Budget, if kept in the system.
Reconcile the trial balance bank lines to the bank statements before using
the TB for reports.

## 4. Bank and mobile-money statements
- **CSV/XLSX**: run `scripts/normalize_bank.py` — it detects date,
  description, debit/credit or signed amount, and balance columns, and
  categorises lines using `assets/categories.csv`.
- **PDF**: extract tables first (see the `pdf` skill), save as CSV, then
  normalise. Check the extracted closing balance equals the PDF's.
- **MoMo merchant statements** (MTN MoMo, Telecel Cash, AT Money): fees and
  e-levy show as separate lines; keep them as `Bank & MoMo charges`.
- Always check: opening + inflows − outflows = closing. If not, a page or
  rows are missing.

## Standard ledger format
Everything is normalised to:

| column | meaning |
|---|---|
| date | ISO `YYYY-MM-DD` |
| description | narration as given |
| amount | signed GHS; + money in, − money out |
| category | from `assets/categories.csv` |
| account | account nickname from the profile |
| reference | cheque / transaction id if present |
| source_file | file it came from |
