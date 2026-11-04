import { createFileRoute, Outlet } from "@tanstack/react-router";
import { LocalNav } from "@/components/desk";

export const Route = createFileRoute("/purchasing")({
  component: PurchasingLayout,
});

function PurchasingLayout() {
  return (
    <div>
      <p className="eyebrow mb-3">Purchasing</p>
      <LocalNav
        links={[
          { to: "/purchasing/review", label: "Review" },
          { to: "/purchasing/quotes", label: "Quotes" },
          { to: "/purchasing/inventory", label: "Inventory" },
          { to: "/purchasing/cash", label: "Cash" },
        ]}
      />
      <Outlet />
    </div>
  );
}

