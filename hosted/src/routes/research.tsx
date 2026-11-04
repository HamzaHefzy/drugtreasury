import { createFileRoute, Outlet } from "@tanstack/react-router";
import { LocalNav } from "@/components/desk";

export const Route = createFileRoute("/research")({
  component: ResearchLayout,
});

function ResearchLayout() {
  return (
    <div>
      <p className="eyebrow mb-3">Research</p>
      <LocalNav
        links={[
          { to: "/research/benchmarks", label: "Public benchmarks" },
          { to: "/research/supplier-forecasts", label: "Supplier forecasts" },
        ]}
      />
      <Outlet />
    </div>
  );
}

