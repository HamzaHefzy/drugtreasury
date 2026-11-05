import { useState, type FormEvent } from "react";
import { MANUAL_FIELDS, manualSource, type ManualKind } from "@/lib/manual-entry";
import { Alert, Field, WsButton } from "@/components/workspace-ui";

const LABELS: Record<ManualKind, string> = {
  cases: "Treatment financial case",
  quotes: "Supplier quote",
  outcomes: "Observed treatment outcome",
};

export function ManualFinancialEntry({
  disabled,
  onStage,
}: {
  disabled: boolean;
  onStage: (kind: ManualKind, file: File) => Promise<void>;
}) {
  const [kind, setKind] = useState<ManualKind | "">("");
  const [values, setValues] = useState<Record<string, string>>({});
  const [error, setError] = useState<string | null>(null);
  async function submit(event: FormEvent) {
    event.preventDefault();
    if (!kind || disabled) return;
    setError(null);
    try {
      await onStage(kind, manualSource(kind, values));
    } catch (error) {
      setError(
        error instanceof Error
          ? error.message
          : "The record could not be prepared. Check the fields and retry.",
      );
    }
  }
  return (
    <section
      className="mt-10 rounded-md border border-rule p-5"
      aria-labelledby="manual-entry-title"
    >
      <h2 id="manual-entry-title" className="display text-xl">
        Enter one financial record
      </h2>
      <p className="my-3 text-sm text-muted-foreground">
        Use an opaque financial reference. Keep patient linkage in your clinic's own system; do not
        enter patient names, birth dates, member IDs or medical record numbers.
      </p>
      <p className="mb-5 text-sm text-muted-foreground">
        Every required value starts blank. Confirm units, collection assumptions and cash limits
        with your clinic. Enter zero only when supported by your evidence. Your entry becomes a
        source CSV retained privately with the staged import; preview and commit are still required.
      </p>
      <form onSubmit={submit} aria-label="Manual financial entry" className="space-y-5">
        <fieldset disabled={disabled} className="space-y-5">
          <Field label="Record to enter">
            <select
              className="field"
              required
              value={kind}
              onChange={(event) => {
                setKind(event.target.value as ManualKind | "");
                setValues({});
                setError(null);
              }}
            >
              <option value="">Choose a record type…</option>
              {Object.entries(LABELS).map(([key, label]) => (
                <option key={key} value={key}>
                  {label}
                </option>
              ))}
            </select>
          </Field>
          {kind && (
            <div className="grid gap-5 md:grid-cols-2">
              {MANUAL_FIELDS[kind].map(([label, key, help]) => (
                <Field key={key} label={label} hint={help}>
                  {key === "collections_complete" ? (
                    <select
                      className="field"
                      name={key}
                      value={values[key] ?? ""}
                      required
                      onChange={(event) => setValues({ ...values, [key]: event.target.value })}
                    >
                      <option value="">Choose completion status…</option>
                      <option value="false">No — still collecting</option>
                      <option value="true">Yes — complete</option>
                    </select>
                  ) : (
                    <input
                      className="field"
                      name={key}
                      value={values[key] ?? ""}
                      required
                      autoComplete="off"
                      type={key.endsWith("_date") || key === "valid_through" ? "date" : "text"}
                      inputMode={
                        key === "ndc"
                          ? "numeric"
                          : /units|cost|collectible|contribution|limit|packages|revenue/.test(key)
                            ? "decimal"
                            : "text"
                      }
                      pattern={key === "ndc" ? "[0-9]{11}" : undefined}
                      maxLength={key === "ndc" ? 11 : 160}
                      onChange={(event) => setValues({ ...values, [key]: event.target.value })}
                    />
                  )}
                </Field>
              ))}
            </div>
          )}
          <WsButton type="submit" disabled={disabled || !kind}>
            Validate and stage record
          </WsButton>
        </fieldset>
        {error && <Alert>{error}</Alert>}
      </form>
    </section>
  );
}
