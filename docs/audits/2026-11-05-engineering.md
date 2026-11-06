# Engineering review — November 5, 2026

Five scoped senior engineering reviews and an additional independent security verification examined the financial engine/model protocol, local clinic operations, hosted database security, website journey, and repository/release structure. This was a bounded source and synthetic-test review, not proof that all defects are absent or a compliance certification. No clinic records or patient information were used, and no outreach was sent.

## Delivered corrections

| Area | Reproduced problem | Correction and evidence |
| --- | --- | --- |
| Supplier trial | Future decision timestamps and computation crossing the freeze window could enter prospective evidence | Past-only decision window, history availability check and completion receipt recheck; [PR33](https://github.com/HamzaHefzy/drugtreasury/pull/33) |
| Acquisition price | A positive sub-cent price rounded to zero | Require at least one cent after normalization; regression and shared browser kit in PR33 |
| Local intake | Simultaneous retries could fail uniqueness instead of returning the same preview | Serialize lookup/insert; deterministic two-writer contention regression; [PR34](https://github.com/HamzaHefzy/drugtreasury/pull/34) |
| Local validation | JSON kinds and unencodable upload text reached storage errors | Reject unsupported kinds/text before mutation; PR34 |
| Hosted retention | Commit RPCs could bypass browser source upload | Forward migration0003 checks exact Storage catalog object, locks it during commit, fails atomically/retryably and restricts immutable source paths; [PR35](https://github.com/HamzaHefzy/drugtreasury/pull/35) |
| Auth cache | Direct sign-in account replacement could retain the previous account's query cache | Clear on SIGNED_IN as well as existing SIGNED_OUT; three synthetic cache tests. Ordinary logout already cleared caches. |
| Clinic journey | Empty/loading states supplied little direction; hardcoded hostname links and inconsistent product terminology | Explicit next actions, retry states, same-site links and neutral company branding. No production claims added. |
| Repository | Long historical README, stale cached default branch, superseded CI jobs without cancellation/time ceilings | Source map/documentation index, origin/HEAD corrected to main, four workflow cancellation groups and per-job timeouts. Existing check names and coverage preserved. |

## Verification scope

The combined Python checkout ran 405 tests: 401 passed and four optional ML tests skipped. The database reviewer ran the full four-migration disposable PostgreSQL17 contract twice; an independent reviewer repeated it and tested two-session source locking and privileged cleanup. These emulate Storage catalog records, not real object upload/download. Website behavioral tests and TypeScript passed at their reviewed source. Current PR checks and subsequent release records supersede historical counts.

The independent review confirmed ordinary logout already clears the query cache; an initial suspicion of a general logout leak was corrected before reporting a finding. No ordinary RLS bypass was established in the reviewed paths.

## Remaining engineering work

- Verify retained source **bytes and canonical linkage** through trusted ingestion. Catalog presence is not content authenticity, and entered review results are not independently computed/verified by the database.
- Complete authenticated HTTP/browser tests across two clinic identities, email recovery, private Storage upload/download and source failure recovery. Account confirmation alone does not prove this journey.
- Retain immutable corrections/reversals and enforce actual deployment tenant permissions for the purchase EvidenceBook. Its local practice labels are not authorization.
- Resolve generated Drizzle schema/snapshot drift before permitting schema generation/push; keep forward migrations immutable.
- Exercise backup/restore, monitoring, credential lifecycle, incident response and approved data handling before patient information or production clinic dependence.
- Validate supplier models on comparable actual quotes and frozen future outcomes. Synthetic model wins and CMS prices cannot establish supplier forecasting performance.

## GitHub disposition

Issues3,9,31 remain open because their evidence and production acceptance criteria remain unresolved. They are not redundant. Issue9 already has local immutability/reuse protections, but audited amendments, deployed tenant controls and real-clinic evidence remain. No historical branch, worktree or applied migration was erased for appearance. Newly merged feature branches can be automatically retired; preserved historical branches need dependency/Lovable/worktree review before deletion.

## Follow-through implementation

After this audit, PR39 delivered the separately persisted hosted action queue with constrained member RPCs, immutable events, safe assignment, optimistic revisions and evidence-required unverified closure. Migrations0003/0004 are applied live. The [release record](../deployments/2026-11-06-action-queue.md) distinguishes schema checks from pending authenticated browser/HTTP acceptance. The separate dependency fix PR40 reduces development advisory findings11→4moderate; production audit reports0.

## Repository enforcement limitation

The GitHub branch-protection API returned403: this private repository requires a supported paid plan for branch protection. The repository remains private; no visibility change or purchase was made. Merge-only settings, source history preservation and CI checks are configured, but required checks/review rules cannot be represented as enforced branch protection. An owner must choose a supported GitHub plan before that control can be enabled.
