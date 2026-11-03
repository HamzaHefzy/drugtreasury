# Presenting DrugTreasury

Start from the repository with `python3 -m drugtreasury web-demo`, then open http://127.0.0.1:8765. No credentials or database setup is needed for the isolated demo. The hosted build has the same views and executes the same Python arithmetic in a browser worker.

## Three-minute walkthrough

1. **Overview:** start with the five scheduled cases. The sample practice has $10,030 in planned purchases. Four current quotes have negative downside contribution. These are fictional purchasing assumptions, not observed practice losses.
2. **Ruxience review:** open the first case. The real Q4 CMS limit is $5.792 per 10 mg; the official crosswalk maps NDC 00069023801 to ten billing units per package. Supplier A at a fictional $80/package yields −$257.65 base economic contribution. Supplier B at $45 yields $95.80 base and $4.48 downside, after the supplied financing assumptions.
3. **Change a real input:** enter $40 for Supplier A and recalculate. Base economic contribution becomes $146.29; downside becomes $55.47. The Python engine now identifies A as eligible. Raise A to $80 and B to $60; neither quote qualifies and the result requires manual review.
4. **Purchase planning:** the scarce $60 package must be reserved for the later case; the $80 package expires before that treatment. A $140 budget covers both cases. A $100 budget returns no complete plan. This tests allocation under shared constraints, not a hypothetical therapy switch.
5. **Payment reconciliation:** show why a $301.23 benchmark spread differs from −$100 of payer-cash contribution on the synthetic $900 invoice. The $200 patient responsibility remains a receivable.
6. **Evidence:** open the official archive links and source hashes. Explain that the forecasting experiment missed 21 of 22 large declines and is excluded from operational purchasing decisions.

Download any decision or purchase plan to inspect its complete inputs and result. In-session edits remain in memory; refreshing restores the demonstration. The persistent ledger and authenticated API are separate, available through `serve` and the CLI.

## What to ask a practice

“Where would these figures come from in your workflow?” “Which cost or payment adjustment is missing?” “Who would own a flagged treatment?” “Can we compare the calculation with a small set of completed cases?”

The pilot should measure contribution error, loss-flag precision/recall, review burden and completed collections against the practice's current method. Real supplier availability, rebates, payer terms and outcomes are necessary before making a savings claim.

## Deployable static build

```sh
python3 -m drugtreasury build-demo /path/to/site/dist
```

The build writes public reference data, UI assets and the exact backend Python arithmetic/evaluation/planning source. A manifest records source SHA-256 hashes. Pyodide 0.29.5 loads from the official project’s documented jsDelivr distribution. No private ledger, token, email log or practice export is bundled. The runtime may take a few seconds to connect on first load; controls indicate readiness.

## Dense treatment workbench

The current layout uses a full-width treatment ledger, exact NDC/unit columns and side-by-side financial outcomes. Quote Analysis expands all ten supplier quotes. Cash Reconciliation shows the $1,500 charge separated into $800 payer-reported cash, $200 patient receivable and $500 adjustment, with zero service-line imbalance. The quote worksheet now shows the exact maximum package price: in the initial Ruxience scenario, $45.44 meets the downside floor after financing; $45.45 fails it. Both still require valid supply and source evidence.
