import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { ClinicNextStep } from "@/components/clinic-next-step";

vi.mock("@tanstack/react-router", () => ({
  Link: ({ to, children, ...props }: { to: string; children: React.ReactNode }) => <a href={to} {...props}>{children}</a>,
}));
afterEach(cleanup);

describe("Clinic next action", () => {
  it("guides an empty clinic to input with the commit boundary explained", () => {
    render(<ClinicNextStep staged={0} committed={0} />);
    expect(screen.getByRole("link", { name: "Add records" })).toHaveAttribute("href", "/app/imports");
    expect(screen.getByText(/review the validated batch before anything is committed/)).toBeInTheDocument();
  });
  it("prioritizes staged imports even when the clinic has committed evidence", () => {
    render(<ClinicNextStep staged={2} committed={4} />);
    expect(screen.getByRole("heading", { name: "Review 2 staged imports" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Review imports" })).toHaveAttribute("href", "/app/imports");
  });
  it("takes a clinic with committed inputs to financial reviews", () => {
    render(<ClinicNextStep staged={0} committed={4} />);
    expect(screen.getByRole("link", { name: "Open financial reviews" })).toHaveAttribute("href", "/app/financial-reviews");
  });
});
