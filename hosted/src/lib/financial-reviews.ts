import type { Database, Json } from "@/integrations/supabase/types";

export type FinancialRecord = { kind: string; payload: Json; import_id: string };
export type FinancialReviewRequest = {
  financial_records: FinancialRecord[];
  source_imports: string[];
};
export type FinancialSnapshot = {
  [key: string]: Json | undefined;
  engine_version: string;
  source_imports: string[];
  externally_verified: false;
  verified_market_value: false;
};
export type SaveReviewArgs = Database["public"]["Functions"]["save_financial_review"]["Args"];
const MAX_BYTES = 1048576;

export async function sha256(bytes: Uint8Array): Promise<string> {
  const hash = await crypto.subtle.digest("SHA-256", new Uint8Array(bytes));
  return Array.from(new Uint8Array(hash), (part) => part.toString(16).padStart(2, "0")).join("");
}

export function reviewRequest(records: FinancialRecord[]): FinancialReviewRequest {
  if (!records.length) throw new Error("Commit clinic records before running a financial review.");
  if (records.length > 5000)
    throw new Error("This clinic has more than 5000 records. No partial review was run.");
  const sources = [...new Set(records.map((record) => record.import_id))].sort();
  if (sources.length > 5000 || sources.some((source) => !source))
    throw new Error("Split this review into an approved bounded source set before continuing.");
  // Preserve the exact ordered JSON used for both hashing and the worker request.
  return {
    financial_records: records.map(({ kind, payload, import_id }) => ({
      kind,
      payload,
      import_id,
    })),
    source_imports: sources,
  };
}

export async function runAndSaveReview({
  clinicId,
  records,
  run,
  loadManifest,
  save,
}: {
  clinicId: string;
  records: FinancialRecord[];
  run: (request: FinancialReviewRequest) => Promise<FinancialSnapshot>;
  loadManifest: () => Promise<Uint8Array>;
  save: (args: SaveReviewArgs) => Promise<string>;
}): Promise<string> {
  const request = reviewRequest(records);
  const input = new TextEncoder().encode(JSON.stringify(request));
  if (input.byteLength > MAX_BYTES)
    throw new Error(
      "The complete clinic review exceeds 1 MiB. No partial review was run or saved.",
    );
  const manifest = await loadManifest();
  // Fail closed if the endpoint returns a login/error document instead of a manifest.
  const parsed = JSON.parse(new TextDecoder().decode(manifest)) as { source_sha256?: unknown };
  if (
    !parsed.source_sha256 ||
    typeof parsed.source_sha256 !== "object" ||
    Array.isArray(parsed.source_sha256) ||
    Object.keys(parsed.source_sha256).length === 0 ||
    Object.values(parsed.source_sha256).some(
      (hash) => typeof hash !== "string" || !/^[a-f0-9]{64}$/.test(hash),
    )
  )
    throw new Error("The engine manifest is unavailable. No review was saved.");
  const [snapshot, manifestHash, inputHash] = await Promise.all([
    run(request),
    sha256(manifest),
    sha256(input),
  ]);
  if (
    typeof snapshot.engine_version !== "string" ||
    !snapshot.engine_version ||
    snapshot.engine_version.length > 120 ||
    snapshot.externally_verified !== false ||
    snapshot.verified_market_value !== false
  )
    throw new Error("The Python engine returned unsupported review metadata. No review was saved.");
  if (
    !Array.isArray(snapshot.source_imports) ||
    snapshot.source_imports.some((id) => typeof id !== "string") ||
    JSON.stringify([...snapshot.source_imports].sort()) !== JSON.stringify(request.source_imports)
  )
    throw new Error("Review evidence does not match the complete source set. No review was saved.");
  if (new TextEncoder().encode(JSON.stringify(snapshot)).byteLength > MAX_BYTES)
    throw new Error("The review snapshot exceeds the storage limit. No review was saved.");
  return save({
    p_clinic: clinicId,
    p_snapshot: snapshot,
    p_engine_version: snapshot.engine_version,
    p_engine_manifest_sha256: manifestHash,
    p_input_sha256: inputHash,
    p_source_import_ids: request.source_imports,
  });
}

export function object(value: Json | undefined): { [key: string]: Json | undefined } {
  return value !== null && typeof value === "object" && !Array.isArray(value) ? value : {};
}
export function list(value: Json | undefined): Json[] {
  return Array.isArray(value) ? value : [];
}
export function text(value: Json | undefined): string {
  return typeof value === "string" ? value : "—";
}
