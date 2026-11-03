# DrugTreasury: the business test we can actually run

November 3, 2026 · Decision memo · Desk research, not customer validation

## The offer

Help an independent rheumatology practice check its next eligible drug purchases, reconcile the resulting invoices, and determine whether the work creates incremental financial value. Start with one location, three to five NDCs, and four weekly purchasing cycles. Keep the clinician’s selected treatment fixed.

The buyer is likely the owner or administrator; purchasing supplies the inputs and finance confirms outcomes. This is a hypothesis to test in meetings, not a claim that clinics have agreed to buy.

## The bottleneck

Drug price prediction alone is a weak starting proposition. We have no private supplier feed, no clinic contract history, and no prospective evidence that our supplier model beats carrying forward the last quote. Public CMS payment limits cannot substitute for the prices a particular practice can actually obtain.

Existing products already cover material parts of this workflow. WeInfuse describes a treatment margin estimator using medication costs and insurance allowables. Besse serves rheumatology and infusion practices with distribution and practice support. SureCost advertises multi-vendor contract pricing and invoice-to-order reconciliation, although suitability and access for a particular physician practice need investigation. These are vendor descriptions, not independent performance findings. Sources: [WeInfuse](https://weinfuse.com/infusion-center-software/estimator/), [Besse](https://www.besse.com/specialties/infusion-and-rheumatology), [SureCost](https://www.surecost.com/pharmacy-vendors).

Our inference: the viable opening is an inexpensive, low-burden review that produces an auditable improvement over a clinic’s actual existing process. The formula or dashboard itself is not a defensible advantage. A future advantage could come from dependable export adapters, permissioned executed-purchase history, contract context, and distribution. None is established today.

## What the implementation must prove

1. **Practical intake.** Accept the clinic’s actual export, with explicit column/date mapping, original-row provenance, and complete-batch validation. No invented prices, repaired NDCs, inferred package units, or silent skipped rows.
2. **Purchasing freedom.** Confirm supplier/site/contract eligibility, exact package, quantity tier, validity and complete cost. An attractive price from an ineligible account is not an opportunity. Ask about exclusivity, minimums and lost rebate tiers before proposing a switch.
3. **Execution evidence.** Capture the intended purchase before advice, then compare the actual executed purchase and invoice with that counterfactual. Merely displaying a lower quote is not a realized saving.
4. **Invoice checks.** Identify discrepancies between a selected quote/order and the invoice; keep potential overcharges separate from issued credits and cash receipt. No automatic recovery or order placement.
5. **Net value.** Include negative results, staff time, program fees and setup allocation. Count each purchase benefit or credit once. Show working-capital release separately from profit.

The current release adds deterministic tools for intake preview, invoice checks and cycle value accounting. They operate on supplied evidence; a reference and a hash establish traceability, not independent verification. The hosted portal remains an example workspace. Private clinic exports belong in the clinic-controlled local pilot until an appropriate data-handling arrangement is in place.

## Where the money could be

Eligible lower all-in purchase cost, documented invoice credits, less incremental buying/reconciliation work, and lower actual financing expense. There may be no value if current suppliers/tools already find the best obtainable price, contract commitments erase the difference, or manual export work is expensive. Do not count the same purchasing difference again as a separate contribution-margin gain. Do not count the face value of released working capital as earnings.

Illustration, not a forecast or proposed subscription price: at $150,000 of genuinely changed monthly spend and $1,000 of incremental program and staff cost, a 0.5% price improvement produces $750 gross benefit and a $250 loss. A 1% improvement produces $1,500 gross and $500 net. The break-even improvement is approximately 0.667%. If only $30,000 can actually change, it rises to approximately 3.333%. Real practice inputs must replace every assumption.

## A falsifiable pilot

Before starting, agree on the comparison process, complete eligible purchase population, staff-time recording, all cost inputs, minimum acceptable net benefit, maximum extra work, and who can authorize paid continuation. The scorecard should treat missing evidence as missing, synthetic data as synthetic, and an unfavorable result as an unfavorable result.

Each weekly cycle:
- Export current quotes/orders and retain original source files.
- Record the intended order before viewing DrugTreasury advice.
- Confirm eligibility and available supply, then have practice staff make the decision.
- Record accepted and rejected suggestions, actual invoice/credits, and added work.
- Compare evidenced value with all incremental costs and the agreed thresholds.

Four cycles can test usability, intake burden and early purchase differences. They cannot mature every rebate, claim or patient collection. Continue collecting those outcomes through their real runout period. Supplier forecasting remains a separate frozen prospective trial; do not select a model using the same outcomes that will be used to advertise its performance.

## What to bring from the clinic meeting

Ask to see one recent difficult purchase and the screen/export used today. Confirm the practice can buy the same NDC from at least two approved sources without losing a larger contractual benefit. Request one small representative quote export and a matching order/invoice/credit set, with a named data owner. Ask what the existing system already catches, how many minutes the proposed process would take, and what measured benefit would justify paying for another tool.

Use the separate Clinic meeting data request for exact fields. Do not request patient names, full charts or school-email attachments containing clinic records. Removing names alone does not establish de-identification.

## Decision today

Proceed with a narrow, evidence-led pilot. Do not claim product-market fit, a market prediction edge, verified clinic savings, or a billion-dollar valuation. The next investment decision should follow an actual export test and a measured comparison against the clinic’s current process.
