import { defineConfig } from "drizzle-kit";

// The exported baseline schema/snapshot is incomplete. Forward SQL migrations
// are reviewed and tracked; generating/pushing from the blank file risks drops.
if (process.argv.some((arg) => ["generate", "push"].includes(arg))) {
  throw new Error("Schema generation/push is disabled until the exported baseline is reconciled. Read docs/HOSTED_RELEASE_CHECKLIST.md; use reviewed forward migrations.");
}

export default defineConfig({
  dialect: "postgresql",
  schema: "./drizzle/schema.ts",
  out: "./drizzle/migrations",
  dbCredentials: {
    url: process.env.LOVABLE_DB_MIGRATION_URL ?? "",
  },
});

