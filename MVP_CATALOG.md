# DrugTreasury audit MVPs

These are three working, read-only financial review workflows for a bounded practice pilot. They use supplied source evidence and deterministic decimal calculations. The included examples are synthetic; no buyer willingness to pay, verified recoveries or predictive market edge is established.

## 1. Quote-to-invoice closeout

**Buyer:** practice administrator or purchasing/finance owner. **Deliverable:** matched exact-product quote/order and invoice exceptions, source-linked cost bridge, separate issued credits and unresolved items. **Money mechanism:** investigate a supported all-in invoice variance; a discrepancy is not entitlement or cash recovery.

```sh
python3 -m drugtreasury invoice-check fixtures/variance_demo.json
```

The example has $55 potential discrepancy, $20 documented issued credit and $35 remaining discrepancy. Missing eligibility or mismatched context withholds conclusions. See [invoice schema](INVOICE_VARIANCE.md).

## 2. Contract-payment exception review

**Buyer:** billing manager or practice administrator with finance support. **Deliverable:** a prioritized line-level queue against documented applicable contract allowances, source evidence and operator-provided filing dates. **Money mechanism:** investigate a supported final allowed-amount shortfall, rather than comparing billed charges, drug costs or ASP with payer cash.

```sh
python3 -m drugtreasury underpayment-review fixtures/underpayment_review.json
```

The example identifies $75 potential allowed shortfall after a documented $25 correction. A correctly adjudicated $200 patient responsibility is not counted as payer underpayment. Exact plan/network/modifier/site/code/units/date context, final status and complete supported rate terms are required. Denials, reversals, missing contracts, duplicate source lines or unsupported terms route to manual review. See [payment schema](UNDERPAYMENTS.md).

## 3. Rebate closeout

**Buyer:** purchasing administrator or finance owner, after checking what its existing GPO already handles. **Deliverable:** documented program/period eligibility, quantity or spend-tier calculation, filing/credit follow-up queue, and traceable claim/credit/receipt stages. **Money mechanism:** pursue a supported unmet administrative step or discrepancy; no automatic entitlement or cash recognition.

```sh
python3 -m drugtreasury rebate-review fixtures/rebate_tracker.json
```

The example separately shows $295 potential earned, $195 claimed, $70 issued and $70 entered received. These overlap; adding them would be wrong. Unknown aggregate/share commitments withhold qualification. An unclaimed program past its entered deadline no longer produces an earned amount. See [rebate schema](REBATE_TRACKER.md).

## A meeting-ready audit packet

```sh
python3 -m drugtreasury audit-packet fixtures/audit_packet.json example-audit.html
```

Open the standalone HTML in a browser or print it; retain the paired `example-audit.json` for complete results and provenance. The report separates all three workflows and never creates a combined recovery or savings number. The hosted example includes a download of the same fictional packet. All labels and source strings are escaped in HTML.

## From demonstration to a paid engagement

Start with a representative clinic-controlled sample, a named data owner and a comparison against the current vendor/GPO/RCM process. Reject the pilot if contracts are uninterpretable, source exports are too burdensome or incumbent tools already resolve the exceptions. Agree on scope, time, fees, all incremental work, evidence runout and continuation thresholds before starting. The [paid-pilot offers](docs/PAID_PILOT_OFFERS.md) are pricing experiments only.

For purchase-value measurement, freeze the intended order before advice using the [local evidence registry](EVIDENCE_BOOK.md), then record the completed cycle and staff/fee costs. That registry is not exposed to the hosted browser. No private source records belong in the hosted fictional workspace or GitHub. Production access control, reviewed data handling, backups, explicit evidence corrections and actual clinic validation remain release gates.
