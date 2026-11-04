// Synthetic practice inputs + Python-generated outputs shipped with the integration kit.
import bootstrapJson from "../../public/bootstrap.json";
import manifestJson from "../../public/engine-manifest.json";

export const bootstrap = bootstrapJson as any;
export const manifest = manifestJson as any;

export type CaseRecord = {
  id: string;
  name: string;
  generic: string;
  hcpcs: string;
  slot: string;
  suite: string;
  case: any;
  report: any;
  reference: any;
  history: any[];
};

export const cases: CaseRecord[] = bootstrap.cases;
export const review = bootstrap.purchase_review;
export const reviewItems: any[] = review.items;

export const caseById = (id: string) => cases.find((c) => c.id === id);
export const reviewById = (id: string) => reviewItems.find((r) => r.case_id === id);

export const needsAttention = reviewItems.filter((r) => r.action !== "compare_quote");
export const comparable = reviewItems.filter((r) => r.action === "compare_quote");

/** Display-only formatting of engine decimal strings. No arithmetic. */
export function usd(v: string | number | null | undefined, opts: { sign?: boolean | undefined } = {}) {
  if (v === null || v === undefined || v === "") return "—";
  const n = Number(v);
  if (!Number.isFinite(n)) return String(v);
  const s = Math.abs(n).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const neg = n < 0 || String(v).trim().startsWith("-");
  if (neg && n !== 0) return `−$${s}`;
  return `${opts.sign && n > 0 ? "+" : ""}$${s}`;
}
export const isNeg = (v: string | null | undefined) => !!v && String(v).trim().startsWith("-") && Number(v) !== 0;

export const ACTION_LABEL: Record<string, string> = {
  compare_quote: "Comparable alternative",
  negotiate: "Price needs attention",
};

export const REASON_LABEL: Record<string, string> = {
  base_below_minimum: "Base contribution below floor",
  downside_below_minimum: "Downside contribution below floor",
  downside_profit_below_floor: "Downside profit below floor",
  base_profit_below_floor: "Base profit below floor",
};
export const reason = (r: string) => REASON_LABEL[r] ?? r.replaceAll("_", " ");

export function downloadJson(name: string, data: unknown) {
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  URL.revokeObjectURL(url);
}

