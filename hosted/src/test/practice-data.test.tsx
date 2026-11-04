import { describe, expect, it } from "vitest";
import { bootstrap, comparable, needsAttention, review } from "@/lib/data";

describe("Today figures come from the saved Python review", () => {
  it("has $670 modeled across 3 alternatives and $0 verified", () => {
    expect(review.modeled_purchase_cash_difference).toBe("670.00");
    expect(comparable.map((r) => r.case_id)).toEqual(["DT-1042", "DT-1044", "DT-1045"]);
    expect(review.verified_realized_savings).toBe("0.00");
  });
  it("flags Orencia and Benlysta as prices needing attention", () => {
    expect(needsAttention.map((r) => r.case_id)).toEqual(["DT-1043", "DT-1046"]);
  });
  it("Ruxience procedure default is $130.80 expected / $7.48 downside", () => {
    expect(bootstrap.procedure_report.base.fully_loaded_profit).toBe("130.80");
    expect(bootstrap.procedure_report.downside.fully_loaded_profit).toBe("7.48");
  });
});

