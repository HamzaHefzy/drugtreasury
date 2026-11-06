import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { actionMutationError, validateActionClosure } from "@/lib/action-queue";
import { ActionDetail } from "@/routes/_authenticated/app.actions";
const rpc = vi.hoisted(() => vi.fn());
vi.mock("@/integrations/supabase/client", () => ({ supabase: { rpc } }));
vi.mock("@tanstack/react-router", () => ({ createFileRoute: () => () => ({}), Link: () => null }));
afterEach(() => { cleanup(); vi.clearAllMocks(); });
const task = { id: "task-1", title: "Investigate invoice", description: "Check the fee", source_reference: "INV-1#line2", review_id: "review-1", finding_key: "invoice:1", status: "open", assigned_to: null, revision: 1 };
const props = { task, memberOptions: <option value="">Unassigned</option>, membersReady: true, onSaved: vi.fn(async () => {}), reload: vi.fn() };
describe("Action queue", () => {
  it("requires both closure note and evidence but allows progress updates without them", () => {
    expect(() => validateActionClosure("resolved", "checked", " ")).toThrow(/evidence/);
    expect(() => validateActionClosure("dismissed", "", "INV-1")).toThrow(/note/);
    expect(() => validateActionClosure("in_progress", "", "")).not.toThrow();
  });
  it("explains the server optimistic revision conflict", () => {
    expect(actionMutationError({ message: "Task changed; reload before updating" })).toMatch(/draft has been kept/);
  });
  it("preserves draft on server conflict and provides a reload action", async () => {
    rpc.mockResolvedValue({ data: null, error: { message: "Task changed; reload before updating" } });
    render(<ActionDetail {...props} />);
    fireEvent.change(screen.getByLabelText("Progress note"), { target: { value: "Called supplier" } });
    fireEvent.click(screen.getByRole("button", { name: "Save action update" }));
    await screen.findByText(/This action changed while you were editing/);
    expect(screen.getByLabelText("Progress note")).toHaveValue("Called supplier");
    fireEvent.click(screen.getByRole("button", { name: "Reload latest action" }));
    expect(props.reload).toHaveBeenCalledOnce();
    expect(props.onSaved).not.toHaveBeenCalled();
  });
  it("blocks submission of a stale draft until the newer revision is acknowledged", async () => {
    const view = render(<ActionDetail {...props} />);
    view.rerender(<ActionDetail {...props} task={{ ...task, revision: 2, status: "in_progress" }} />);
    expect(screen.getByRole("button", { name: "Save action update" })).toBeDisabled();
    fireEvent.click(screen.getByRole("button", { name: "use revision 2 for this draft" }));
    await waitFor(() => expect(screen.getByRole("button", { name: "Save action update" })).toBeEnabled());
  });
});
