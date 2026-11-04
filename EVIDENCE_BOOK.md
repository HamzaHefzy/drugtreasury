# Frozen local pilot evidence

This registry receives an intended order before a future advice timestamp and stores completed cycle inputs/results without overwriting them. It extends the stateless [pilot scorecard](PILOT_VALUE.md). It is a local evidence receipt, not source-document authentication, bank verification or production tenant authorization.

## API and CLI

`EvidenceBook(db_path, clock=None)` exposes `freeze(practice_id,event_id,counterfactual,advice_at)`, `record(practice_id,request,intent_ids)` and `report(practice_id,cycle_id=None)`; always call `close()`. The optional clock is for direct unit tests, never an HTTP/CLI input. Persistent routes and CLI examples are listed in [API.md](API.md).

Freeze input is the scorecard counterfactual object **without recorded_at**: normalized NDC, package, positive whole quantity, units_per_package, uom, USD currency, all_in_complete, all_in_cost, and source; optional documented unconditional rebates follow the scorecard schema. The server injects its current UTC receipt timestamp and requires advice_at strictly later. Repeating identical practice/event/baseline/advice returns the original frozen receipt even after the advice date; changed content conflicts. An input received today cannot be backdated into a prior pilot.

Record input is a completed scorecard request plus an event-to-intent mapping. Every purchase event must map to a receipt in the same practice. Omit each counterfactual to let the registry insert the frozen snapshot, or supply that exact snapshot. Advice must match the frozen planned timestamp; execution must follow advice and cannot exceed server receipt time. The cycle must have ended. The ordinary scorecard checks its full cost, eligibility and chronology rules; incomplete and negative outcomes remain visible in the saved report.

The final snapshot retains request, result, intent mapping, receipt time and input/request/report/snapshot hashes. Identical replay returns it unchanged; a different request under the same cycle ID conflicts. SQLite transactions atomically store the cycle and its evidence reservations, with uniqueness constraints and UPDATE/DELETE guards. Failed finalization leaves no partial cycle or reservations.

## Credit and execution identity

Every evidenced invoice **line** and frozen intent is reserved once per practice, including losing executions. Use stable line-level purchase_reference values, not one shared invoice header for many unrelated lines. Credits use a unified identity namespace: both canonical IDs and memo source references are reserved. Reusing a memo under a different ID cannot create another recovery, within a cycle or in a later cycle.

For an unconditional rebate, `reference` is the canonical credit ID and `source_reference` is its memo identity. For already embedded purchase credits, pair every entry of `purchase_credit_ids` with `purchase_credit_sources: {credit_id: memo_reference}`. Recovered credits already carry credit_id and reference. A token reused across distinct credit components is rejected; an ID and memo that happen to be identical within one component are accepted. Rebate and submitted credit identities are reserved conservatively even if the scorecard excluded their benefit. Counterfactual credit terms must use canonical identities too. Different names for the same real document cannot be detected without a shared source identity.

## Boundaries and corrections

Practice IDs are lookup scopes. The local API token is an administrator credential with access to all scopes; this is not per-user or tenant authorization. Local clock receipts and caller-supplied source references do not prove that advice, documents or payments are authentic. The registry cannot detect omitted purchases, understated staff costs or falsified documents. Host this database only within an approved local data process; it is not exposed through the hosted fictional portal worker.

Existing records cannot be edited or deleted through the registry. There is no automatic amendment, release-of-reservation, cash-posting or accounting-reversal workflow. Do not finalize a material typo merely to test it. A future correction process must preserve original evidence and account for prior reservations explicitly. Production access control, backups, recovery and actual clinic sample validation remain release gates.

Validation: `python3 -m unittest discover -s tests -p 'test_evidence_book*.py' -v`.
