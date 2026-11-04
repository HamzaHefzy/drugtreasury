import { createFileRoute, redirect } from "@tanstack/react-router";

export const Route = createFileRoute("/purchasing/")({
  beforeLoad: () => {
    throw redirect({ to: "/purchasing/review" });
  },
});

