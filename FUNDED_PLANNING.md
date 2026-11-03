# Purchasing with dated funding constraints

The existing exact purchasing solver can now enforce cash timing during its search. Add `funding` to the same request used by `plan-portfolio` or `/v1/portfolio-plan`. It returns `portfolio-exact-1.1` in this mode. Without `funding`, existing behavior remains available.

```sh
python3 -m drugtreasury plan-portfolio fixtures/funded_portfolio.json
```

The synthetic example has no opening cash. A prior receivable is assumed to pay $120 on October 10. The $100 supplier requires payment October 5; the $110 supplier allows payment October 20. The treatment is scheduled October 15, with its own $200 collections expected October 30. The cheapest quote is unfundable. The exact solver finds the $110 quote, covers the same treatment, satisfies contribution floors and preserves the reserve in both collection scenarios. A funding capacity is never treated as an actual bank deposit or an automatic credit draw.

## Additional fields

`funding` uses the exact cash-calendar schema from `fixtures/cash_calendar.json`: `start_date,end_date,opening_cash,minimum_reserve,obligations,receipts`; optional `committed_credit_limit`. Start must equal the decision date. Opening cash is a beginning-of-day balance. This calendar contains obligations and receivables **outside the newly generated purchases and planned treatment collections**.

Each case additionally supplies:

- `base_collection_date` and `downside_collection_date`; neither may precede service, and downside cannot precede base.
- `collection_source_reference`, identifying the operator's collection-timing assumption.

Each usable supplier quote additionally supplies:

- `payment_due_date`, the explicit date its purchased packages must be paid.
- `payment_terms_source`, identifying the dated supplier terms.

Every usable quote's payment date and every planned case's downside collection date must be inside the funding horizon. A quote cannot evade a funding check by moving its bill beyond the horizon. Existing unrelated events beyond that horizon remain separately reported by the cash calendar.

Treatment cash amounts are derived from the same base/downside collectible rates used for contribution. Do not repeat planned case collections in `funding.receipts`; duplicate case receipts are rejected. Unpaid on-hand inventory must appear in existing obligations if applicable; consuming already-received stock creates no new purchase payment. Already-paid invoices and cash already included in opening balance must not be supplied again.

## How the search works

The solver checks every candidate against the tightest dated cash capacity across both scenarios. Supplier obligations occur before same-day receipts. Credit is a supplied committed funding capacity, not an executed draw. The complete fixed schedule's receipts provide an optimistic bound while purchases are assigned; further assignments only add outflows. Violating that bound therefore safely prunes the branch. At a complete allocation it is the actual supplied scenario projection.

All packages from a quote have the same explicit due date. Cumulative new payables are therefore determined by how much of each resource's capacity was consumed. The existing memoization key remains sufficient; the solver does not collapse financially different timing states or merely reject one cheap plan after optimization. It searches other complete allocations when a candidate fails funding.

The objective remains minimum supplied acquisition cost plus the existing per-case financing assumptions, with purchase cash as the tie-break. Financing duration assumptions remain explicit; the dated model does not automatically calculate actual interest charges. Include separately sourced actual finance obligations in the funding calendar when needed. Supplier dates, payment amounts and committed credit remain operator assumptions; no bank settlement or supplier terms are inferred from CMS.

## Output and failure behavior

An optimal result contains `funding.cash_calendar`, including daily balances, first funding date, required reserve-preserving funding, unused-after-horizon amounts and cash-conservation checks. `unfunded_after_committed_credit` must be zero in both scenarios for a selected plan. If every complete plan fails a margin, supply, budget or funding constraint, status is `manual_review` with no partial recommendation. Exhausting the existing search bound returns `search_limit_reached`, never an optimal claim.

The contract-derived `/v1/portfolio-contract-plan` route supports the same fields. Its receipt amounts come from resolved contract rates, retaining contract/mapping/price evidence. Caller-supplied collectible guesses cannot override those rates.

Validation includes the cheaper-but-unfundable example; same-day debit ordering; delayed and reduced collections; reserves; existing obligations; committed credit; on-hand stock; evidence and horizon failures; HTTP/contract integration; and 100 deterministic small problems compared with independent day-by-day exhaustive enumeration of every supplier assignment. These tests establish implementation behavior, not financial benefit in a real practice.
