export const ACTION_STATUSES = ["open", "in_progress", "resolved", "dismissed"] as const;
export type ActionStatus = (typeof ACTION_STATUSES)[number];
export const actionStatusLabel = (status: string) => status.replaceAll("_", " ");
export function validateActionClosure(status: ActionStatus, note: string, evidence: string) {
  if (["resolved", "dismissed"].includes(status) && (!note.trim() || !evidence.trim()))
    throw new Error("A resolution note and evidence reference are required to resolve or dismiss an action.");
}
export function actionMutationError(error: unknown) {
  const message = error instanceof Error ? error.message : typeof error === "object" && error && "message" in error ? String(error.message) : "The action could not be saved.";
  return /revision|stale|conflict|task changed|40001/i.test(message)
    ? "This action changed while you were editing. Reload the latest action, review its history, then apply your update again. Your draft has been kept."
    : message;
}
