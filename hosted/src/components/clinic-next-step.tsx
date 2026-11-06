import { Link } from "@tanstack/react-router";

export function ClinicNextStep({ staged, committed }: { staged: number; committed: number }) {
  return (
      <section aria-labelledby="next-step-h" className="mb-9 rounded-md border border-rule bg-ledger p-5 md:p-6">
        <p className="eyebrow mb-2">Your next step</p>
        <h2 id="next-step-h" className="text-xl font-semibold">{staged ? `Review ${staged} staged ${staged === 1 ? "import" : "imports"}` : committed ? "Turn your saved evidence into a review" : "Add your first financial record"}</h2>
        <p className="mt-2 max-w-2xl text-sm text-muted-foreground">{staged ? "Check each batch and its source before committing. Staged files do not change your saved records." : committed ? "Open financial reviews to check committed evidence, run the Python review and retain its result. Add related records when the review identifies missing evidence." : "Start with one record or a canonical CSV or JSON file. You will review the validated batch before anything is committed. Do not include patient identifiers."}</p>
        <div className="mt-4 flex flex-wrap gap-4 text-sm">
          <Link to={committed && !staged ? "/app/financial-reviews" : "/app/imports"} className="inline-flex rounded-md bg-primary px-4 py-2 font-medium text-primary-foreground">{staged ? "Review imports" : committed ? "Open financial reviews" : "Add records"}</Link>
          {committed > 0 && <Link to="/app/actions" className="inline-flex items-center text-primary underline">Track follow-up actions</Link>}
          <Link to="/app/profile" className="inline-flex items-center text-primary underline">Check clinic profile</Link>
        </div>
      </section>
  );
}
