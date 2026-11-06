import { supabase } from "@/integrations/supabase/client";
import type { StageResult } from "@/lib/financial-imports";

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
export function sourcePath(clinicId: string, importId: string, kind: string) {
  if (!UUID.test(clinicId) || !UUID.test(importId))
    throw new Error("Invalid private source identity.");
  if (!["cases", "quotes", "outcomes", "underpayments", "rebates", "invoice"].includes(kind))
    throw new Error("Unsupported source type.");
  return `${clinicId}/${importId}/source.${["cases", "quotes", "outcomes"].includes(kind) ? "csv" : "json"}`;
}

export async function preserveSource(
  clinicId: string,
  stage: StageResult,
  kind: string,
  file: File,
) {
  if (stage.status !== "staged") return { status: "not_uploaded" as const };
  const path = sourcePath(clinicId, stage.import_id, kind);
  if (file.size > 1024 * 1024) throw new Error("Original source exceeds 1 MiB.");
  const bytes = await file.arrayBuffer();
  const hash = Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256", bytes)))
    .map((byte) => byte.toString(16).padStart(2, "0"))
    .join("");
  const contentType = ["cases", "quotes", "outcomes"].includes(kind)
    ? "text/csv"
    : "application/json";
  // A File carries its local name into multipart requests. A fresh Blob does not.
  const anonymousSource = new Blob([bytes], { type: contentType });
  const { error } = await supabase.storage.from("sources").upload(path, anonymousSource, {
    upsert: false,
    contentType,
    metadata: { original_sha256: hash },
  });
  if (error) {
    if (String(error.statusCode) === "409") {
      const existing = await supabase.storage.from("sources").download(path);
      if (existing.error || !existing.data)
        throw new Error("Existing source could not be verified. Nothing was overwritten; retry after access is restored.");
      const existingBytes = await existing.data.arrayBuffer();
      const existingHash = Array.from(new Uint8Array(await crypto.subtle.digest("SHA-256", existingBytes)))
        .map((byte) => byte.toString(16).padStart(2, "0"))
        .join("");
      if (existingHash !== hash)
        throw new Error("A different source is already retained for this import. Nothing was overwritten. Use the original file or create a new import.");
      return { status: "already_exists" as const, original_sha256: hash };
    }
    throw new Error(
      "Original source was not preserved. Check your membership, connection and staged-import ownership, then retry with the same file.",
    );
  }
  return { status: "stored" as const, original_sha256: hash };
}

export class MissingSourceError extends Error {}
export async function downloadSource(clinicId: string, importId: string, kind: string) {
  const { data, error } = await supabase.storage
    .from("sources")
    .download(sourcePath(clinicId, importId, kind));
  if (error) {
    if (String(error.statusCode) === "404" || error.message === "Object not found")
      throw new MissingSourceError(
        "No original file is available for this import. Canonical records remain separate.",
      );
    throw new Error(
      "Original source could not be accessed. Check your membership and connection, then retry.",
    );
  }
  if (!data)
    throw new MissingSourceError(
      "No original file is available for this import. Canonical records remain separate.",
    );
  return data;
}
