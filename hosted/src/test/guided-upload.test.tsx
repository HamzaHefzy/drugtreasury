import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import { GuidedUpload } from "@/components/guided-upload";
afterEach(cleanup);
function file(name = "quotes.csv", size?: number) {
  const result = new File(["quote_id,supplier\nQ1,ACME"], name, { type: "text/csv" });
  Object.defineProperty(result, "text", { value: async () => "quote_id,supplier\nQ1,ACME" });
  if (size !== undefined) Object.defineProperty(result, "size", { value: size });
  return result;
}
const inspection = { status: "inspected", headers: ["quote_id", "supplier"], fields: ["quote_id", "supplier"], suggestions: [{ source: "quote_id", canonical: "quote_id" }, { source: "supplier", canonical: "supplier" }], suggested_kind: "quotes" };
function setup() { const run = vi.fn().mockResolvedValue(inspection); const onStage = vi.fn(async () => {}); render(<GuidedUpload disabled={false} run={run} onStage={onStage} />); return { run, onStage }; }
function choose(source: File) { fireEvent.change(screen.getByLabelText("Choose a CSV or JSON file"), { target: { files: [source] } }); }
describe("Guided local file upload", () => {
  it("does not read, validate or transmit a selected file automatically", () => {
    const { run, onStage } = setup(); choose(file());
    expect(run).not.toHaveBeenCalled(); expect(onStage).not.toHaveBeenCalled();
    expect(screen.queryByRole("button", { name: "Send file for staged review" })).not.toBeInTheDocument();
  });
  it("blocks files above the exact 1 MiB limit and unsupported workbooks", () => {
    const { run } = setup(); choose(file("large.csv", 1048577));
    expect(screen.getByRole("alert")).toHaveTextContent("1,048,576 bytes");
    choose(file("export.xlsx")); expect(screen.getByRole("alert")).toHaveTextContent("not supported");
    expect(run).not.toHaveBeenCalled();
  });
  it("accepts the exact byte bound without starting a check, including drag and drop", () => {
    const { run, onStage } = setup();
    const input = screen.getByLabelText("Choose a CSV or JSON file");
    fireEvent.drop(input.closest("div")!, { dataTransfer: { files: [file("boundary.csv", 1048576)] } });
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("1,048,576 bytes");
    expect(run).not.toHaveBeenCalled(); expect(onStage).not.toHaveBeenCalled();
  });
  it("keeps blocked headers out of the mapping and prevents transmission", async () => {
    const { run, onStage } = setup();
    run.mockResolvedValueOnce({ status: "blocked", headers: [], fields: [], suggestions: [], diagnostics: [{ row: 1, message: "Remove unsupported source columns before choosing the file." }] });
    choose(file()); fireEvent.click(screen.getByRole("button", { name: "Inspect column names locally" }));
    await screen.findByText(/source file is not ready for mapping/);
    expect(screen.queryByText("Confirm column mapping")).not.toBeInTheDocument();
    expect(onStage).not.toHaveBeenCalled();
  });
  it("requires dataset and mapping confirmation, local preview and separate transmission approval", async () => {
    const { run, onStage } = setup(); const source = file(); choose(source);
    fireEvent.click(screen.getByRole("button", { name: "Inspect column names locally" }));
    await screen.findByText(/Recognized headers suggest/);
    expect(screen.getByLabelText("Confirm source type")).toHaveValue("");
    fireEvent.change(screen.getByLabelText("Confirm source type"), { target: { value: "quotes" } });
    fireEvent.click(screen.getByRole("button", { name: "Inspect column names locally" }));
    await screen.findByLabelText("Column 1: quote_id");
    expect(screen.getByRole("button", { name: "Check file locally" })).toBeDisabled();
    fireEvent.click(screen.getByLabelText(/I confirm this source type/));
    run.mockResolvedValueOnce({ status: "validated", row_count: 1, normalized_csv: "canonical", diagnostics: [] });
    fireEvent.click(screen.getByRole("button", { name: "Check file locally" }));
    await screen.findByText(/Local validation passed/);
    expect(onStage).not.toHaveBeenCalled();
    expect(screen.getByRole("button", { name: "Send file for staged review" })).toBeDisabled();
    fireEvent.click(screen.getByLabelText(/I approve sending/));
    fireEvent.click(screen.getByRole("button", { name: "Send file for staged review" }));
    await waitFor(() => expect(onStage).toHaveBeenCalledWith("quotes", source, "canonical"));
    expect(screen.queryByText("ACME")).not.toBeInTheDocument();
  });
});
