# Ready-appointment capacity planner

Implemented November 5, 2026. This is a standard-library Python, review-only planning component. It is not an EHR scheduler, booking service, clinical clearance decision, individual nurse assignment system or complete clinic operating platform. It does not persist or transmit bookings. Run it with fictional records until the actual deployment and data-handling scope are approved.

## Run the example

```sh
python -m drugtreasury clinic-operations-plan fixtures/clinic_operations.json
```

Authenticated local API: `POST /v1/clinic-operations-plan` with `{"request":...}`. Existing API bearer authentication applies. The `clinic_id` is a trace reference, not a new tenant-authorization mechanism; this operation is not connected to the hosted Supabase workspace or clinical EHR. The request/result are not automatically stored in clinic profiles.

The fictional fixture has two chairs, four 15-minute slots, and two ready appointments. Each appointment requires two clinic-defined staff units at its start and one afterward; the pooled capacity is two units. Both appointments can fit, with starts at 09:00 and 09:30. An additional chair does not remove the entered start-workload constraint. The fixture demonstrates feasibility under supplied assumptions; it does not establish extra clinic visits, hours saved, safe staffing ratios or economic improvement over an actual baseline.

## Exact request schema

| Field | Meaning |
| --- | --- |
| `clinic_id` | Opaque clinic reference |
| `decision_at`, `planning_start` | Explicit-offset ISO timestamps; start must be at/after decision |
| `slot_minutes` | Integer 5–60; uniform slot duration |
| `slot_count` | Integer 1–96; horizon within one clinic day, with midnight endpoint allowed |
| `staff_capacity_units` | Nonnegative integer vector with one capacity per slot |
| `capacity_source_reference` | Evidence defining the clinic's load-unit convention and capacity assumptions |
| `priority_policy_reference` | Clinic policy defining operational priorities; never patient profitability ranking |
| `chairs` | One to eight `{chair_id,available_slots,source_reference}` objects |
| `appointments` | Zero to twelve appointment objects below |
| `max_nodes` | Optional integer 1–250000; default 50000 |

Each appointment requires `appointment_id`, `earliest_start_slot`, `latest_start_slot`, `duration_slots`, `allowed_chair_ids`, `staff_load_units`, `operational_priority_weight`, `source_reference`, `readiness`. The latest start plus duration must fit the horizon. All numeric fields here are integers, not decimal money strings; booleans and floats are rejected. Loads have one integer per occupied slot and can model a clinic-approved heavier start period. Zero load is accepted only as an explicitly supplied clinic assumption, not inferred safe unattended care.

`readiness` has exactly four keys: `clinical_release`, `drug_availability`, `authorization`, `coverage`. Each requires `{status,known_at,source_reference}`. Status is `ready`, `not_required`, `pending` or `blocked`; known time cannot be after the decision. Clinical release must be `ready`. Other prerequisites allow a clinic-attested `not_required`; the model does not decide whether a requirement applies. A source reference is an assertion, not independent verification. Authorization/coverage review is not a payer payment guarantee.

Pending/blocked prerequisites are excluded from this **ready-work proposal** and remain visible with reasons. They are not canceled, denied care or removed from an EHR. A staff member must resolve the underlying issue. The model is unsuitable as a general forward scheduler that silently requires all future care to have same-day clearance.

## Search and output

The lexicographic objective is:

1. Maximize the number of completed ready appointments.
2. Among equal counts, maximize supplied operational-priority weights.
3. Among equal counts/weights, minimize total start delay from earliest allowed starts.

It does not rank by reimbursement, predicted margin, payer, diagnosis or protected attributes. Supplied priorities still require clinical/operational review; software cannot establish that a priority policy is fair or medically appropriate.

Exact bounded branch-and-bound explores allowed start/chair choices and omission. It checks chair availability/overlap, every slot's load/capacity and original windows/durations. No unsupported demand, extra staff or shortened treatment is invented. A completed search returns `optimal=true` for this model/entered data only. A node limit returns `search_limit_reached`, `optimal=false` and the best feasible partial proposal found. An empty incomplete proposal is possible; it is not proof that no feasible assignment exists.

Results include model version, decision/horizon, normalized input hash, source references, assignments with start/end times, readiness exclusions, unscheduled ready work, per-slot usage and idle unit-slots/chair-slots. No percentage uplift is claimed without a validated baseline. Reordered input rows produce the same normalized plan/hash. End times are exclusive. The grid uses the explicit offset supplied in `planning_start`; there is no IANA-time-zone/DST calendar or holiday/break inference.

## Constraints the clinic must supply or keep outside this component

Pooled staff units do not establish individual nurse credentials, concurrent-care limits, supervision, pharmacy preparation, emergency cover, breaks, required monitoring, equipment, product handling or duration uncertainty. Approved chair restrictions and pooled capacity can encode some restrictions, but cannot express every clinical/workforce rule. Do not use the proposal to change a clinical window, choose therapy/dose, omit observation or pool opened single-dose vials. The responsible clinician/operations team must approve the whole schedule in the incumbent system.

The next validation is a retrospective reconstruction with authorized data and actual resources, followed by shadow review of constrained proposals. Add richer constraints and an appropriate larger-scale solver only after measuring what binds. Existing capacity vendors already cover this category; a small exact solver is a useful foundation and test oracle, not a commercial differentiator by itself.

## Verification

The unit suite compares 50 seeded small instances against an independent Cartesian-product oracle. It separately exercises start congestion, per-slot invariants, chair/window restrictions, all prerequisite statuses, bounded-search behavior, ordering/no-mutation and invalid inputs. Actual CLI and authenticated HTTP tests verify command dispatch, no-authority flags, readiness exclusions and validation errors. These are implementation tests, not a clinical safety assessment or actual efficiency study.

## Search refinement 1.1

The search now prunes against an optimistic lexicographic bound on remaining count, priority and delay before consuming its node budget. It also skips chair-equivalent placements only when availability, current occupancy and every remaining appointment’s chair eligibility match. Restrictive-chair cases remain distinct.

A synthetic 12-appointment/8-chair zero-delay case previously reached 50,000 nodes without certifying its already-best candidate. Version1.1 proves the same objective in13 expanded nodes. This is a model/search benchmark, not clinic throughput improvement. The independent exhaustive-oracle cases still agree, and a separate adversarial test preserves an A-only appointment by placing flexible work in B.
