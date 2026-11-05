/** Canonical financial fields; labels match the local clinic intake. No inferred values. */
export const MANUAL_FIELDS = {
  cases: [
    [
      "Case reference",
      "case_id",
      "Use a random financial reference such as CASE-104. Keep any patient linkage in the clinic’s own system.",
    ],
    ["Decision date", "decision_date", "When the purchasing decision is being evaluated."],
    ["Service date", "service_date", "Scheduled administration date."],
    ["Drug NDC", "ndc", "Exactly 11 digits from the package or supplier record."],
    [
      "Billable units",
      "billable_units",
      "Number of billing units expected to be billed; not automatically the number of vials.",
    ],
    [
      "Consumed units",
      "consumed_units",
      "Total drug units consumed in the same unit convention used for this case.",
    ],
    [
      "Units per package",
      "units_per_package",
      "Drug units in one quoted package, using the same convention as consumed units.",
    ],
    [
      "Inventory available",
      "available_inventory_units",
      "Available drug units already held. Enter 0 only if confirmed.",
    ],
    [
      "Inventory cost per unit ($)",
      "inventory_cost_per_unit",
      "Documented acquisition cost for one inventory unit.",
    ],
    [
      "Expected collectible per billable unit ($)",
      "net_collectible_per_unit",
      "Documented estimate of net collections, not merely billed charges or a CMS payment limit.",
    ],
    [
      "Downside collectible per billable unit ($)",
      "downside_net_collectible_per_unit",
      "Conservative collection scenario supported by clinic assumptions.",
    ],
    [
      "Minimum case contribution ($)",
      "minimum_contribution",
      "Clinic’s required contribution after modeled drug costs. This model does not include all operating costs.",
    ],
    [
      "Purchase cash limit ($)",
      "capital_limit",
      "Maximum purchase cash the clinic permits for this case.",
    ],
  ],
  quotes: [
    ["Case reference", "case_id", "Must match an already committed case."],
    ["Quote reference", "quote_id", "Stable supplier quote reference within this case."],
    ["Supplier", "supplier", "Supplier name or clinic supplier code."],
    ["Drug NDC", "ndc", "Exactly 11 digits; must match the case."],
    ["Quoted date", "quoted_date", "Date issued by the supplier."],
    ["Valid through", "valid_through", "Last date on which the quoted terms apply."],
    ["Available date", "available_date", "Earliest confirmed delivery or availability date."],
    [
      "Available packages",
      "available_packages",
      "Number of packages the supplier can supply under this quote.",
    ],
    [
      "Landed cost per package ($)",
      "landed_cost_per_package",
      "Complete package cost including applicable fees and freight. Do not enter a per-unit price.",
    ],
  ],
  outcomes: [
    ["Case reference", "case_id", "Must match a committed case."],
    [
      "Purchased quote reference",
      "observed_quote_id",
      "Quote actually selected; must belong to this case.",
    ],
    ["Outcome date", "outcome_date", "Date the outcome evidence was observed."],
    [
      "Collections complete",
      "collections_complete",
      "Choose true only after collection evidence is complete.",
    ],
    [
      "Actual consumed drug cost ($)",
      "actual_consumed_cost",
      "Observed acquisition cost of drug consumed for the case.",
    ],
    [
      "Actual collected revenue ($)",
      "actual_collected_revenue",
      "Observed collections. Do not substitute billed charges.",
    ],
    [
      "CMS payment limit ($)",
      "cms_payment_limit",
      "Documented comparator required by the existing outcome backtest; this is not actual collections.",
    ],
  ],
} as const;
export type ManualKind = keyof typeof MANUAL_FIELDS;

/** CSV serialization only: preserve decimal strings and leading-zero identifiers. */
export function manualCsv(kind: ManualKind, values: Record<string, string>): string {
  const fields = MANUAL_FIELDS[kind].map((definition) => definition[1]);
  if (fields.some((field) => typeof values[field] !== "string" || !values[field]!.trim()))
    throw new Error("Complete every required financial field before validating.");
  const quote = (value: string) => '"' + value.replaceAll('"', '""') + '"';
  return (
    [fields.map(quote).join(","), fields.map((field) => quote(values[field]!)).join(",")].join(
      "\n",
    ) + "\n"
  );
}

export function manualSource(kind: ManualKind, values: Record<string, string>): File {
  return new File([manualCsv(kind, values)], "manual-" + kind + ".csv", {
    type: "text/csv;charset=utf-8",
  });
}
