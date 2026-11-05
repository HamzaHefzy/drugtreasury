# Prospective supplier ML shadow trial

`drugtreasury.quote_ml_trial.QuoteMLTrial` adds a separate durable trial for the optional histogram-boosting quote model. The earlier `QuoteTrial` and its tables/behavior remain unchanged. This records entered supplier quotes for research; it neither orders drugs nor proves savings or market advantage.

## Interface

Create `QuoteMLTrial(path)` in an approved local private-data location. Call `close()` when finished. There is no outgoing supplier connection.

- `freeze(request)` accepts the exact `quote_ml.forecast` request: `context`, `observations`, `decision_at`, `target_date`, `packages`, `method="hist_gradient_boosting"`. Server time must be within five minutes after the declared decision, never before it, and before the target date. Every input receipt must already be available at decision time. The time gate is checked again after fitting finishes. Public callers cannot submit a freeze clock.
- The receipt includes `prediction_id`, `fingerprint`, `protocol_id`, `frozen_at`, `status`, `prediction`, `target_date`, `replayed` and `externally_timestamped=false`. The database retains the complete request/result, model source hashes and dependency version through the protocol fingerprint. Preserve the environment/lockfile alongside exported trial evidence for reproducibility; a source fingerprint is not a serialized fitted estimator.
- `record(prediction_id, observation)` accepts one complete observation from the existing supplier schema. The NDC, supplier, site, contract, package units/UOM, USD currency, quantity tier and real/synthetic type must match exactly. The observation must be on the exact target date and have become available after the freeze and no later than the actual local receipt. Missing target-day quotes are not replaced by nearest-date or carried-forward quotes.
- `report()` returns `trial`, `groups`, and `limitations`. Groups separate protocol, real/synthetic type, exact context, horizon and package count. They retain every frozen decision, including abstentions and missing outcomes.

Freezing an identical request again within the time gate returns the existing receipt. A changed request cannot overwrite the same protocol/context/evidence-type/decision-date/target/package slot. Changing code or dependency version creates a distinct protocol and therefore a separately reported group; aggregate comparisons across protocols require an explicit analysis plan.

The first locally received entered outcome is primary. Identical outcomes replay idempotently. A conflicting immutable observation ID is rejected; a distinct revision ID appends a nonprimary record. Later revisions never silently replace the scored quote. SQLite triggers reject application-level update/delete operations; a database administrator can still change storage. This is local audit evidence, not an independent timestamp attestation or verification that the primary quote was the first published supplier quote.

## What is scored

Reports show `frozen`, `abstained`, `abstention_rate`, `outcomes_received`, `scored`, `awaiting`, and per-decision rows with fingerprints and receipt times. A received outcome for an abstention is counted and retained without inventing a model forecast. Missing optional ML dependencies produce an explicit frozen `dependency_unavailable` abstention, rather than silently substituting another model. Invalid input remains an error and is not recorded as a valid decision.

For nonabstained decisions with outcomes, reports compute package-dollar absolute error against the frozen ML point and frozen last-known exact-context quote, plus underquote flags and coverage of the frozen two-sided interval. `model_mae` and `last_quote_mae` use the same scored decisions; abstention outcomes do not inflate the baseline comparison sample. `interval_coverage` is observed empirical coverage, not a future guarantee. No price forecast is a firm offer, availability check, observed invoice saving or purchase approval.

Predeclare the intended contexts, horizon, date range and outcome-collection procedure. Continue collecting target-day quotes even when no purchase occurs; otherwise missing outcomes and selective participation can bias performance. A local freeze mechanism cannot prevent an operator from omitting unsuccessful predictions, selecting a different database, or changing protocols. Prospective real supplier data and independent process review remain necessary before any operational claim.

## Probabilistic tournament protocol

The same trial commands also accept `method=probabilistic_tournament`. The protocol manifest includes the new model source and method; its groups remain separate from the earlier histogram model. Frozen calibrated decline probabilities receive Brier scores and fixed 20/50/80% threshold counts when a primary exact target quote arrives. Missing probabilities and forecast abstentions are not silently scored as correct. See [the probabilistic protocol](PROBABILISTIC_QUOTE_RESEARCH.md). No real-market outcomes or production approval are implied.
