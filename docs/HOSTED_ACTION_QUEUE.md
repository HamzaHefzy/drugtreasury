# Hosted action queue

Open **Clinic workspace → Actions** (`/app/actions`) after signing in and selecting a clinic. This is a separate hosted queue; it does not synchronize the local SQLite work queue.

1. Commit the required financial inputs and run/save a financial review.
2. In that review, select **Create a follow-up action**. The queue preselects the source review when it is among the latest100 available reviews.
3. Enter a stable finding key, an action title, description and source reference. Choose a current clinic member or leave it unassigned. Use opaque invoice/import references, not patient identifiers.
4. Filter open/in-progress/all actions, select one, and record progress. Every saved update retains actor, revision, status, assignment, note and evidence reference in immutable history.
5. Resolving or dismissing requires a note and retrievable evidence reference. These are entered assertions: closure remains unverified and never adds recovered cash or savings.

An existing same-clinic finding key in the same review returns its existing action without replacing content or assignment. Reusing that key for a different review fails explicitly; it does not silently merge distinct source reviews. Choose a new key or deliberately continue the original action after reviewing its provenance. Automatic longitudinal finding reconciliation is not implemented.

Updates require the last observed revision. If another operator changes the action first, the database rejects the stale update. The browser preserves the draft, offers reload and requires acknowledgement of the new revision before resubmission. Review the history first.

## Authorization and persistence

Forward migration0004 creates `follow_up_tasks`, `follow_up_task_events` and three constrained RPCs: `create_follow_up_task`, `update_follow_up_task`, `list_clinic_task_members`. Clients have member-scoped SELECT only; direct insert/update/delete and event spoofing are denied. RPCs verify clinic/review links and current assignee membership. Member listing returns approved profile display labels and roles, not auth-user records or email addresses.

Creation uses a transaction advisory lock for a clinic/finding key; task updates lock the task and compare the expected revision. Events and task changes commit atomically. Service-role/database-administrator privileges remain trusted infrastructure and can defeat application-level immutability; this is not tamper-proof attestation.

The UI displays the latest1000 tasks/events and latest100 source reviews. These bounds are labelled; a full archive/search and export workflow is future work. Source references are text, not uploaded attachments or independently authenticated financial documents. No automatic reminders, supplier messages, billing submissions or scheduling actions are sent.

## Verification

The disposable PostgreSQL17 contract and independent adversarial checks cover cross-clinic/anonymous denial, foreign reviews/assignees, duplicate creation, stale revisions, closure evidence, direct mutation and event spoofing. UI regressions cover closure validation and conflicting/stale draft behavior. Credentialed HTTP/browser multi-user acceptance remains a separate release gate.
