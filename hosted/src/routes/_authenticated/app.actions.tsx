import { createFileRoute, Link } from "@tanstack/react-router";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { supabase } from "@/integrations/supabase/client";
import { useWorkspace } from "@/lib/workspace";
import { ACTION_STATUSES, actionStatusLabel, actionMutationError, validateActionClosure, type ActionStatus } from "@/lib/action-queue";
import { Alert, Field, WsButton, WsHeading, fmtDate } from "@/components/workspace-ui";

export const Route = createFileRoute("/_authenticated/app/actions")({
  validateSearch: (search: Record<string, unknown>): { review?: string } => typeof search["review"] === "string" && /^[0-9a-f-]{36}$/i.test(search["review"]) ? { review: search["review"] } : {},
  head: () => ({ meta: [{ title: "Actions — DrugTreasury workspace" }, { name: "robots", content: "noindex" }] }),
  component: Actions,
});
function Actions() {
  const { clinic, userId, loading } = useWorkspace();
  const { review } = Route.useSearch();
  if (loading) return <p role="status">Loading your clinic…</p>;
  if (!clinic) return <p><Link to="/app/onboarding" className="text-primary underline">Create a clinic</Link> before adding actions.</p>;
  return <ClinicActions key={`${userId}:${clinic.id}`} clinicId={clinic.id} clinicName={clinic.name} userId={userId} initialReview={review} />;
}
function ClinicActions({ clinicId, clinicName, userId, initialReview }: { clinicId: string; clinicName: string; userId: string; initialReview?: string | undefined }) {
  const qc = useQueryClient();
  const [filter, setFilter] = useState("active");
  const [selected, setSelected] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const key = ["clinic-actions", userId, clinicId];
  const tasks = useQuery({ queryKey: key, queryFn: async () => {
    const { data, error } = await supabase.from("follow_up_tasks").select("*").eq("clinic_id", clinicId).order("updated_at", { ascending: false }).limit(1000);
    if (error) throw error; return data;
  }});
  const reviews = useQuery({ queryKey: ["action-source-reviews", userId, clinicId], queryFn: async () => {
    const { data, error } = await supabase.from("financial_reviews").select("id,created_at").eq("clinic_id", clinicId).order("created_at", { ascending: false }).limit(100);
    if (error) throw error; return data;
  }});
  const members = useQuery({ queryKey: ["action-members", userId, clinicId], queryFn: async () => {
    const { data, error } = await supabase.rpc("list_clinic_task_members", { p_clinic: clinicId });
    if (error) throw error; return data;
  }});
  const history = useQuery({ enabled: !!selected, queryKey: ["action-events", userId, clinicId, selected], queryFn: async () => {
    const { data, error } = await supabase.from("follow_up_task_events").select("*").eq("clinic_id", clinicId).eq("task_id", selected!).order("revision", { ascending: false }).limit(1000);
    if (error) throw error; return data;
  }});
  const [reviewId, setReviewId] = useState(initialReview ?? "");
  const chosenReview = reviewId ? (reviews.data?.some(r => r.id === reviewId) ? reviewId : "") : reviews.data?.[0]?.id || "";
  async function create(e: FormEvent<HTMLFormElement>) {
    e.preventDefault(); const form = e.currentTarget; const fields = new FormData(form);
    setBusy(true); setError(null); setMessage(null);
    try {
      const { data, error } = await supabase.rpc("create_follow_up_task", {
        p_clinic: clinicId, p_review: chosenReview, p_finding_key: String(fields.get("finding") ?? "").trim(),
        p_title: String(fields.get("title") ?? "").trim(), p_description: String(fields.get("description") ?? "").trim(),
        p_source_reference: String(fields.get("source") ?? "").trim(), p_assigned_to: String(fields.get("assignee") ?? "") || null,
      });
      if (error) throw error;
      const result = data as { task_id: string; duplicate?: boolean };
      setSelected(result.task_id); setMessage(result.duplicate ? "This finding already has an action. The existing action is selected; it was not changed." : "Action saved. Review its progress and evidence below.");
      if (!result.duplicate) form.reset();
      await qc.invalidateQueries({ queryKey: key });
    } catch (err) { setError(actionMutationError(err)); } finally { setBusy(false); }
  }
  const active = tasks.data?.find(t => t.id === selected);
  const visible = tasks.data?.filter(t => filter === "all" || (filter === "active" ? ["open", "in_progress"].includes(t.status) : t.status === filter));
  const memberOptions = <><option value="">Unassigned</option>{members.data?.map(m => <option key={m.user_id} value={m.user_id}>{m.display_label} · {m.role}</option>)}</>;
  return <div>
    <WsHeading eyebrow={clinicName} title="Actions">Assign follow-up work to a saved review finding, retain the source reference and record what happened. Closing an action does not verify a recovery or add monetary savings.</WsHeading>
    <details className="mb-8 rounded-md border border-rule bg-ledger p-5" open={!tasks.data?.length}>
      <summary className="cursor-pointer text-lg font-semibold">Create an action from a saved review</summary>
      <p className="my-3 text-sm text-muted-foreground">Copy the finding key and source reference from a saved review. Reusing the same finding key in that review opens its existing action. Use opaque financial references; no patient identifiers.</p>
      {reviewId && reviews.data && !chosenReview && <Alert tone="info">The requested review is not in this clinic’s latest 100 saved reviews. Choose an available review below; no source has been substituted.</Alert>}
      {reviews.isPending && <p role="status">Loading saved reviews…</p>}
      {reviews.error && <Alert>Saved reviews could not be loaded. <WsButton variant="quiet" onClick={() => reviews.refetch()}>Try again</WsButton></Alert>}
      {reviews.data?.length === 0 ? <p className="text-sm">Run and save a financial review before creating an action. <Link to="/app/financial-reviews" className="text-primary underline">Open financial reviews</Link></p> : <form onSubmit={create} className="grid gap-4 md:grid-cols-2">
        <Field label="Saved financial review"><select className="field" required value={chosenReview} onChange={e => setReviewId(e.target.value)}><option value="" disabled>Choose a review</option>{reviews.data?.map(r => <option key={r.id} value={r.id}>{fmtDate(r.created_at)} · {r.id}</option>)}</select></Field>
        <Field label="Finding key" hint="Stable reference, such as invoice:INV-104#line-2. Reuse it for the same finding."><input name="finding" className="field" required maxLength={200} /></Field>
        <Field label="Action title"><input name="title" className="field" required maxLength={200} /></Field>
        <Field label="Source reference"><input name="source" className="field" required maxLength={500} /></Field>
        <Field label="Follow-up description"><textarea name="description" className="field" required maxLength={4000} rows={3} /></Field>
        <Field label="Assign to clinic member"><select name="assignee" className="field" disabled={!members.data}>{memberOptions}</select></Field>
        <div><WsButton type="submit" disabled={busy || !chosenReview || !members.data}>{busy ? "Saving…" : "Create action"}</WsButton></div>
      </form>}
    </details>
    {members.error && <Alert>Clinic members could not be loaded. <WsButton variant="quiet" onClick={() => members.refetch()}>Try again</WsButton></Alert>}
    {error && <div className="mb-4"><Alert>{error}</Alert></div>}{message && <div className="mb-4"><Alert tone="info">{message}</Alert></div>}
    <div className="mb-5 max-w-xs"><Field label="Show actions"><select className="field" value={filter} onChange={e => setFilter(e.target.value)}><option value="active">Open and in progress</option><option value="all">All statuses</option>{ACTION_STATUSES.map(s => <option key={s} value={s}>{actionStatusLabel(s)}</option>)}</select></Field></div>
    {tasks.isPending && <p role="status">Loading clinic actions…</p>}
    {tasks.error && <Alert>Actions could not be loaded. <WsButton variant="quiet" onClick={() => tasks.refetch()}>Try again</WsButton></Alert>}
    <div className="grid gap-7 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.25fr)]">
      <section aria-label="Action queue"><p className="eyebrow mb-3">Latest 1,000 actions</p><ul className="divide-y divide-rule border-y border-rule">{visible?.map(t => <li key={t.id} className="py-4"><button className={`text-left font-semibold underline ${selected === t.id ? "text-primary" : ""}`} onClick={() => setSelected(t.id)}>{t.title}</button><p className="mt-1 text-sm capitalize">{actionStatusLabel(t.status)} · {members.data?.find(m => m.user_id === t.assigned_to)?.display_label ?? (t.assigned_to ? "Clinic member" : "Unassigned")}</p><p className="mt-1 break-all text-xs text-muted-foreground">{t.finding_key} · Updated {fmtDate(t.updated_at)}</p></li>)}</ul>{visible?.length === 0 && <p className="py-5 text-sm text-muted-foreground">{tasks.data?.length ? "No actions match this status. Choose another filter to see the rest." : "No actions yet. Create one from a saved financial review above."}</p>}</section>
      <section aria-label="Selected action">{active ? <ActionDetail key={active.id} task={active} memberOptions={memberOptions} membersReady={!!members.data} onSaved={async () => { await Promise.all([qc.invalidateQueries({ queryKey: key }), qc.invalidateQueries({ queryKey: ["action-events", userId, clinicId, active.id] })]); }} reload={() => tasks.refetch()} /> : <p className="text-sm text-muted-foreground">Select an action to update its assignment, status and evidence.</p>}
        {active && <div className="mt-7"><h3 className="eyebrow mb-3">Event history · latest 1,000 events</h3>{history.isPending && <p role="status">Loading event history…</p>}{history.error && <Alert>History could not be loaded. <WsButton variant="quiet" onClick={() => history.refetch()}>Try again</WsButton></Alert>}<ol className="space-y-4">{history.data?.map(event => <li key={event.id} className="border-l-2 border-rule pl-4 text-sm"><p className="font-medium capitalize">{event.event_type} · {actionStatusLabel(event.status)} · revision {event.revision}</p><p className="text-xs text-muted-foreground">{fmtDate(event.created_at)} · {members.data?.find(m => m.user_id === event.actor)?.display_label ?? "Clinic member"}</p><p className="mt-1 text-xs">Assigned to: {members.data?.find(m => m.user_id === event.assigned_to)?.display_label ?? (event.assigned_to ? "Clinic member" : "Unassigned")}</p>{event.note && <p className="mt-1 whitespace-pre-wrap break-words">{event.note}</p>}{event.evidence_reference && <p className="mt-1 break-all">Evidence: {event.evidence_reference}</p>}</li>)}</ol></div>}
      </section>
    </div>
  </div>;
}

type Task = { id: string; title: string; description: string; source_reference: string; review_id: string; finding_key: string; status: string; assigned_to: string | null; revision: number };
export function ActionDetail({ task, memberOptions, membersReady, onSaved, reload }: { task: Task; memberOptions: React.ReactNode; membersReady: boolean; onSaved: () => Promise<void>; reload: () => unknown }) {
  const [status, setStatus] = useState<ActionStatus>(task.status as ActionStatus);
  const [assignee, setAssignee] = useState(task.assigned_to ?? "");
  const [note, setNote] = useState(""); const [evidence, setEvidence] = useState("");
  const [revision, setRevision] = useState(task.revision);
  const [busy, setBusy] = useState(false); const [error, setError] = useState<string | null>(null); const [saved, setSaved] = useState(false);
  const stale = revision !== task.revision;
  const closing = ["resolved", "dismissed"].includes(status);
  async function update(e: FormEvent) {
    e.preventDefault(); setError(null); setSaved(false);
    try {
      validateActionClosure(status, note, evidence); setBusy(true);
      const { data, error } = await supabase.rpc("update_follow_up_task", { p_task: task.id, p_expected_revision: revision, p_status: status, p_assigned_to: assignee || null, p_note: note.trim(), p_evidence_reference: evidence.trim() });
      if (error) throw error;
      setRevision((data as { revision: number }).revision); setSaved(true); setNote(""); setEvidence(""); await onSaved();
    } catch (err) { setError(actionMutationError(err)); } finally { setBusy(false); }
  }
  return <div className="rounded-md border border-rule p-5"><h2 className="text-xl font-semibold">{task.title}</h2><p className="my-3 whitespace-pre-wrap break-words text-sm">{task.description}</p><dl className="mb-5 space-y-2 text-xs"><div><dt className="text-muted-foreground">Saved review</dt><dd className="break-all">{task.review_id}</dd></div><div><dt className="text-muted-foreground">Finding and source</dt><dd className="break-all">{task.finding_key}<br />{task.source_reference}</dd></div></dl>
    {stale && <Alert tone="info">A newer revision is available. Your draft is preserved. Latest status: {actionStatusLabel(task.status)}. Review the history, then <button className="underline" onClick={() => { setRevision(task.revision); setError(null); }}>use revision {task.revision} for this draft</button>.</Alert>}
    <form onSubmit={update} className="space-y-4"><Field label="Status"><select className="field" value={status} onChange={e => setStatus(e.target.value as ActionStatus)}>{ACTION_STATUSES.map(s => <option key={s} value={s}>{actionStatusLabel(s)}</option>)}</select></Field><Field label="Assignee"><select className="field" value={assignee} onChange={e => setAssignee(e.target.value)} disabled={!membersReady}>{memberOptions}</select></Field><Field label={closing ? "Resolution note (required)" : "Progress note"}><textarea className="field" rows={3} required={closing} maxLength={4000} value={note} onChange={e => setNote(e.target.value)} /></Field><Field label={closing ? "Resolution evidence reference (required)" : "Evidence reference"} hint="Document ID, import reference or another retrievable financial record. No patient identifiers."><input className="field" required={closing} maxLength={500} value={evidence} onChange={e => setEvidence(e.target.value)} /></Field><p className="text-xs text-muted-foreground">Resolved and dismissed are workflow statuses. Evidence is entered by clinic members and is not independently verified recovery or savings.</p>{error && <Alert>{error} <button type="button" className="underline" onClick={() => reload()}>Reload latest action</button></Alert>}{saved && <Alert tone="ok">Update saved with an event in the history.</Alert>}<WsButton type="submit" disabled={busy || stale || !membersReady}>{busy ? "Saving…" : "Save action update"}</WsButton></form>
  </div>;
}
