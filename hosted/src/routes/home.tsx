import { createFileRoute } from "@tanstack/react-router";
import html from "../../public/drugtreasury-home.html?raw";

// Renders the exact portable homepage markup so the live port and this preview stay identical.
const body = (html.match(/<body[^>]*>([\s\S]*)<\/body>/)?.[1] ?? "").trim();
const title = "DrugTreasury — Drug-finance review for private rheumatology practices";
const description =
  "DrugTreasury compares exact-product supplier quotes, reconciles quotes to invoices, tracks documented contract shortfalls and rebates, and organizes records in separate clinic workspaces.";

export const Route = createFileRoute("/home")({
  head: () => ({
    meta: [
      { title },
      { name: "description", content: description },
      { property: "og:title", content: title },
      { property: "og:description", content: description },
      { property: "og:type", content: "website" },
      { name: "twitter:card", content: "summary" },
    ],
    links: [{ rel: "stylesheet", href: "/drugtreasury-home.css" }],
  }),
  component: HomePage,
});

function HomePage() {
  return <div className="dth" dangerouslySetInnerHTML={{ __html: body }} />;
}

