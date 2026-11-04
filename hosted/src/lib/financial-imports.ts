import type { Json } from "@/integrations/supabase/types";

export type Diagnostic = { row: number; message: string };
export type ImportPreview = {
  status: "validated" | "blocked";
  row_count: number;
  diagnostics: Diagnostic[];
  canonical_content: string | null;
};
export type StageResult = {
  import_id: string;
  status: string;
  duplicate: boolean;
  row_count: number;
  diagnostics: Diagnostic[];
  source_sha256: string;
  normalized_sha256: string | null;
};

/** A worker failure or blocked Python validation must never reach the stage RPC. */
export async function prepareFinancialImport(
  validate: (input: { kind: string; content: string }) => Promise<ImportPreview>,
  kind: string,
  content: string,
): Promise<ImportPreview> {
  const result = await validate({ kind, content });
  if (
    result.status === "validated" &&
    (!result.canonical_content || result.diagnostics.length > 0)
  ) {
    throw new Error(
      "The Python validator did not return a valid canonical batch. Nothing was staged.",
    );
  }
  return result;
}

export function diagnostics(value: Json): Diagnostic[] {
  if (!Array.isArray(value)) return [];
  return value.flatMap((item) => {
    if (!item || typeof item !== "object" || Array.isArray(item)) return [];
    return typeof item["message"] === "string" && typeof item["row"] === "number"
      ? [{ row: item["row"], message: item["message"] }]
      : [];
  });
}

/** Canonical rows have nested evidence; preserve it instead of displaying a fake line count. */
export function importRows(payload: Json | null): Record<string, Json | undefined>[] {
  if (!payload) return [];
  const rows = Array.isArray(payload) ? payload : [payload];
  return rows.filter(
    (row): row is Record<string, Json | undefined> =>
      row !== null && typeof row === "object" && !Array.isArray(row),
  );
}
