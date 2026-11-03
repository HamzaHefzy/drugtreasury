# Presenting DrugTreasury

Run `python3 -m drugtreasury web-demo` and open http://127.0.0.1:8765. This is an isolated synthetic pilot, with official CMS benchmark references. It does not open the practice ledger or place orders. The hosted static version executes the exact backend Python source in a browser worker.

## A three-minute purchase review

1. **Purchase review:** five physician-selected treatments, three qualifying same-NDC alternatives. The $670 total is a modeled purchase cash difference from fictional quotes. Two cases require new quotes. Verified realized savings remain $0.
2. **Ruxience:** Supplier A costs $800 for ten packages. B costs $450. B has $95.80 expected and $4.48 downside contribution after the supplied financing assumptions. The cent-exact price ceiling is $45.44/package. This is a thin downside cushion, not proof of a profitable actual treatment.
3. **Test a quote:** change Supplier A to $40/package. The current quote becomes eligible, and the batch difference falls from $670 to $320. Change A to $80 and B to $60: neither Ruxience quote meets the floors, and its difference is excluded. Downside collections cannot exceed base collections.
4. **Save review:** saves a synthetic review note in this browser, keyed to the input hash. It is not an order or evidence of realized savings. A changed input invalidates the prior reviewed status. Quotes reset on refresh; saved review notes persist locally and can be exported.
5. **Cash planning:** evaluate the current five-case batch first. The two initial margin exceptions prevent a complete plan. Use the calculated ceilings to test Orencia B at $900/package and Benlysta B at $545/package: the original batch requires $8,580 cash, and a $10,000 opening balance with $1,000 reserve is fundable; $8,000 is insufficient. A disclosure retains the isolated dated funding tutorial. With $0 opening cash, the solver chooses the $110 quote due October 20; the $100 quote due October 5 cannot be funded. With $100 opening cash, the lower quote becomes fundable. With $0 opening and $0 prior collection, there is no funded plan.
6. **Results & evidence:** see separate quote opportunity, verified savings, and review counts. The synthetic 835 separates payer-reported cash, patient receivable and contractual adjustment. Source archives and hashes are available on demand. Research is behind a disclosure, separate from operational purchasing.

## Research honesty

The old point-price model detected only one of 22 large benchmark declines. A new historical-tail warning detects 19, with 53 false alarms and three misses on the same 112 retrospective observations. Its tail scenario is exceeded 11 times. The new rule was designed after examining these data; it is exploratory, not a passed independent forecasting test. Neither model sets operational purchase assumptions. No warning means neither safety nor guaranteed collections.

The operational value proposition is a decision a practice can act on today: compare an available quote, negotiate to an exact financial ceiling, and check dated cash. Its business value still needs actual supplier quotes, executed invoices and measured staff effort. See PURCHASE_REVIEW_BUSINESS.md.

## Build and reproduce

```sh
python3 -m drugtreasury purchase-review fixtures/purchase_review.json
python3 -m drugtreasury decline-research data/public/cms_history.csv /tmp/decline_guard.json
python3 -m drugtreasury build-demo /path/to/site/dist
python3 -m unittest discover -s tests -v
```

Build output includes public benchmark snapshots, fictional inputs, UI assets, and exact Python arithmetic, quote review, allocation and funding sources. engine-manifest.json records their hashes. Pyodide 0.29.5 loads from the project distribution on jsDelivr. No private ledger, credential or practice export is included. Initial results are a precomputed snapshot; scenario controls enable when Python is ready. This pilot is not a production integration, supplier availability feed, price refresh service, clinical recommendation, authorization system or bank reconciliation.
