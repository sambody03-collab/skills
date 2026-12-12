# Ghana compliance notes for an education institution

**Status: compiled December 2026 from public GRA/SSNIT guidance as last known.
Rates and bands change with each national budget. Before filing or paying,
confirm on gra.gov.gh / ssnit.org.gh or with ITQAN's auditor, and update this
file and `assets/config.example.json`.** When you cite a rate to the user, say
it needs confirming.

## Calendar of recurring obligations

| Obligation | Basis | Due (usual) |
|---|---|---|
| SSNIT Tier 1 + Tier 2 | Basic salary of all employees for month M | 14th of month M+1 |
| PAYE | Employees' taxable pay for month M | 15th of month M+1 |
| Withholding tax (WHT) deducted from suppliers | Payments in month M | 15th of month M+1 |
| VAT/levies return (only if VAT-registered) | Taxable supplies in month M | Last working day of M+1 |
| Corporate income tax provisional instalments (if taxable) | Estimated chargeable income | Quarterly |
| Annual corporate tax return (if taxable) | Financial year | 4 months after year end |
| Annual PAYE reconciliation | Calendar year | 31 March following year |
| Registrar of Companies / ORC annual return | Entity | Anniversary of incorporation |

Late payment attracts penalties and interest: the forecast must hold cash for
these on their due dates.

## SSNIT (three-tier pensions)
- Total 18.5% of **basic** salary: employer 13%, employee 5.5% (deducted).
- Of the 18.5%: 13.5% goes to SSNIT (Tier 1, of which 2.5% passes to NHIA),
  5% goes to the Tier 2 occupational scheme trustee.
- Employee's 5.5% is deductible for PAYE.
- Tier 3 (voluntary) contributions are tax-deductible up to a cap; check it.

## PAYE
- Progressive monthly bands applied to taxable pay (gross − employee SSNIT −
  allowable reliefs). Last known resident monthly bands (from 2024) are in
  `assets/config.example.json` under `paye_monthly_bands`; **verify for the
  current year before use**.
- Benefits in kind (housing, vehicles, children's free tuition for staff) can
  be taxable. Staff-child fee waivers are a common education-sector gap.

## Withholding tax on payments to suppliers (resident, last known)
- Goods 3%, works 5%, services 7.5%, rent of property 8–15% depending on type.
- Applies above a per-payment threshold set by GRA; check it.
- Issue WHT credit certificates to suppliers.

## VAT and levies
- **Educational services by an approved institution are VAT-exempt** — tuition
  carries no VAT. Separate trading (canteen run as a business, uniform/book
  sales, event hire) may be taxable.
- Exempt suppliers usually cannot reclaim input VAT: treat VAT on purchases as
  a cost in budgets.
- The VAT regime was reformed for 2026 (removal of the COVID-19 levy,
  restructuring of NHIL/GETFund and the registration threshold). Confirm the
  current position before registering or pricing taxable sales.

## Income tax status
- A company limited by guarantee, NGO or trust running an educational
  institution may hold exempt status for income from its charitable purpose —
  this needs a GRA confirmation letter. A private for-profit school pays
  corporate income tax (standard rate 25% last known; check sector rates).
- Record the status and its evidence in `itqan-profile.md`.

## Other
- Rent paid: WHT applies; landlord may also owe rent tax.
- Electronic transfer levy (E-levy) on MoMo transfers was abolished in 2025;
  older statements may still show it.
- Donations and grants: keep agreements; report restricted use to donors.
