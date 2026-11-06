/* Cycle cost-value workbench. Shared Python owns all accounting. */
window.Value = (() => {
  let request,
    result,
    dirty = false,
    revision = 0,
    serial = 0;
  const init = () => {
    if (!request) {
      request = structuredClone(DATA.value_request);
      result = structuredClone(DATA.value_report);
    }
  };
  const field = (key, label, value, step = "0.01") =>
    `<div class="form-row"><label for="value-${key}">${label}</label><input id="value-${key}" name="${key}" type="number" min="0" step="${step}" value="${esc(value)}" required></div>`;
  const row = (label, value) =>
    `<div class="decision-line"><span>${label}</span><strong>${value}</strong></div>`;
  function capture(form) {
    const v = Object.fromEntries(new FormData(form));
    const q = structuredClone(request),
      p = q.purchases[0];
    p.counterfactual.all_in_cost = v.before;
    p.actual.all_in_cost = v.actual;
    p.counterfactual.source = v.counterfactual
      ? DATA.value_request.purchases[0].counterfactual.source
      : "";
    p.actual.eligible = !!v.eligible;
    p.counterfactual.all_in_complete = p.actual.all_in_complete = !!v.complete;
    q.program_costs = {
      staff: [{ minutes: v.minutes, loaded_hourly_rate: v.rate }],
      incremental_fees: v.fees,
      setup_allocation: v.setup,
    };
    if (v.minimum !== q.acceptance.minimum_net_value)
      q.acceptance.agreed_at = q.cycle_started_at;
    q.acceptance.minimum_net_value = v.minimum;
    q.cash_released = v.cash;
    q.changed_spend = v.before;
    q.synthetic = true;
    q.recovered_credits =
      v.credit === "0" || v.credit === "0.00"
        ? []
        : [
            {
              ...structuredClone(DATA.value_request.recovered_credits[0]),
              amount: v.credit,
            },
          ];
    return q;
  }
  function output() {
    if (dirty)
      return `<section class="panel"><div class="eyebrow">INPUTS CHANGED</div><h2>Recalculate this cycle.</h2><p>Previous amounts are withheld until the updated inputs have been checked.</p></section>`;
    const r = result;
    return `<section class="econ-verdict"><div class="eyebrow">SYNTHETIC CYCLE · AFTER INCREMENTAL COSTS</div><h2>${r.decision === "negative_pilot" ? "The example does not cover its costs." : "Does the work pay for itself?"}</h2><div class="forecast-number">${usd(r.net_value)}</div><p>Entered net cost value. ${r.decision === "negative_pilot" ? "Recorded burden exceeds eligible benefits." : "A positive example is not evidence of real clinic savings."}</p></section><section class="panel"><div class="eyebrow">VALUE BRIDGE</div>${row("Evidenced executed cost difference", usd(r.evidenced_executed_cost_difference))}${row("Entered posted credits · separate purchases", usd(r.entered_recovered_credits))}${row("Staff, fees and allocated setup", usd(r.total_incremental_burden))}${row("Net cost value", usd(r.net_value))}<p>Only supported entries count. Estimates, nominal working-capital release and contingent rebates do not enter this result.</p></section><section class="panel"><div class="eyebrow">EVIDENCE & BURDEN</div>${row("Eligible purchase events", `${r.evidenced_executions.length} of ${request.purchases.length}`)}${row("Recorded staff time", esc(r.recorded_staff_minutes) + " minutes")}${row("Working capital released · excluded", usd(r.cash_released))}${row("Break-even comparable spend", r.break_even_changed_spend === null ? "No positive rate" : usd(r.break_even_changed_spend))}<p>${esc(r.break_even_assumption)}</p><h3>${r.decision === "negative_pilot" ? "Negative example" : r.decision === "continue" ? "Entered thresholds met" : "More evidence required"}</h3><p>${r.synthetic ? "This is synthetic data; it cannot establish a successful clinic outcome. " : ""}${r.acceptance_pre_agreed ? "Thresholds were recorded before the example cycle." : "Thresholds were not recorded before the cycle."} Evidence is entered and is not externally verified.</p>${r.missing_purchase_evidence.length || r.credit_issues.length ? `<div class="callout">${r.missing_purchase_evidence.map((x) => `${esc(x.event_id)}: ${esc(x.reasons.join(", ").replaceAll("_", " "))}`).join("<br>")}${r.credit_issues.map((x) => `<br>${esc(x.credit_id)}: ${esc(x.reason.replaceAll("_", " "))}`).join("")}</div>` : ""}<details><summary>Evidence record & calculation inputs</summary><p>Cycle ${esc(r.cycle_id)} · ${esc(request.cycle_started_at)} through ${esc(request.cycle_ended_at)}</p><p>Intended purchase: ${esc(request.purchases[0]?.counterfactual.source)}<br>Executed purchase: ${esc(request.purchases[0]?.purchase_reference)}</p><div class="source-hash">Input SHA-256 ${esc(r.input_sha256)}</div><p>Market validation: no. No bank reconciliation or external document verification is performed.</p></details></section>`;
  }
  function page() {
    init();
    const p = request.purchases[0],
      c = request.program_costs;
    return (
      heading(
        "Measured value",
        "Measure the benefit after the work, fees and evidence gaps.",
        `<button class="btn" data-value="export" ${dirty ? "disabled" : ""}>Export cycle record ↓</button>`,
      ) +
      `<div class="econ-context">${badge("FICTIONAL CYCLE · NOT CLINIC RESULTS", "amber")}<span>Estimated opportunities remain separate from evidenced purchase differences.</span></div><div class="economics-layout"><section class="panel economics-input"><div class="eyebrow">ONE-CYCLE EXAMPLE</div><h2>From intended order to actual cost.</h2><p>Test how cost changes and added work affect the value. The baseline was recorded before the advice; the executed purchase must match the same NDC, package and quantity.</p><form id="value-form"><div class="form-inline">${field("before", "Saved intended all-in cost ($)", p.counterfactual.all_in_cost)}${field("actual", "Actual all-in cost ($)", p.actual.all_in_cost)}</div><div class="form-inline">${field("credit", "Separate posted credit ($)", request.recovered_credits[0]?.amount || "0")}${field("cash", "Working capital released ($)", request.cash_released)}</div><p class="body-note">The credit is for a separate prior purchase with its own memo. Costs here are before rebates. Working-capital release is displayed separately and does not increase net value.</p><h3>Incremental program cost</h3><div class="form-inline">${field("minutes", "Total staff minutes", c.staff[0].minutes, "1")}${field("rate", "Loaded staff cost / hour ($)", c.staff[0].loaded_hourly_rate)}</div><div class="form-inline">${field("fees", "Incremental fees ($)", c.incremental_fees)}${field("setup", "Allocated setup cost ($)", c.setup_allocation)}</div><details><summary>Evidence checks & agreed threshold</summary><p>NDC ${esc(p.actual.ndc)} · ${esc(p.actual.quantity)} ${esc(p.actual.package)} · USD. The matching product, source references and cycle timestamps are retained in the exported record.</p><label class="checklist-row"><input name="counterfactual" type="checkbox" ${p.counterfactual.source ? "checked" : ""}><span>Intended purchase was documented before advice</span></label><label class="checklist-row"><input name="eligible" type="checkbox" ${p.actual.eligible ? "checked" : ""}><span>Executed purchase has dated eligibility evidence</span></label><label class="checklist-row"><input name="complete" type="checkbox" ${p.actual.all_in_complete ? "checked" : ""}><span>Both costs include all purchase charges</span></label>${field("minimum", "Pre-agreed minimum net value ($)", request.acceptance.minimum_net_value)}<p>The example also requires complete execution evidence and at least one evidenced purchase. Editing this threshold makes the example hypothetical and invalidates its pre-agreed status. Real thresholds must be agreed with the practice before work starts.</p></details><div class="actions"><button class="btn primary" type="submit" data-engine ${engineReady ? "" : "disabled"}>Calculate net value</button><button class="btn" type="button" data-value="reset">Reset example</button></div><p class="body-note" id="value-dirty" role="status">${dirty ? "Inputs changed. Recalculate to refresh the result." : ""}</p><div class="error" role="alert"></div></form></section><div id="value-output" class="economics-output" aria-live="polite">${output()}</div></div><section class="panel evidence-section"><div class="eyebrow">BEFORE MEASURING REAL VALUE</div><h2>Agree on the comparison before measuring it.</h2><p>Include every eligible purchasing cycle, rejected suggestions, negative outcomes and added work. A saved contemporaneous intended order is required; a cheaper price reconstructed after the fact is excluded.</p><p><a href="/business-test.md" download>Business test & acceptance criteria ↗</a> · <a href="/clinic-meeting-data-request.md" download>Exact clinic data request ↗</a> · <a href="/pilot-value.md" download>Complete scorecard input guide ↗</a></p><p>Use the local backend for a multi-purchase clinic-controlled scorecard. This hosted workspace contains examples; it is not a clinic records system.</p></section>`
    );
  }
  document.addEventListener("input", (e) => {
    if (!e.target.closest("#value-form")) return;
    request = capture(e.target.closest("#value-form"));
    dirty = true;
    revision++;
    $("#value-dirty").textContent =
      "Inputs changed. Recalculate to refresh the result.";
    $("#value-output").innerHTML = output();
    $$('[data-value="export"]').forEach((b) => (b.disabled = true));
  });
  document.addEventListener("click", (e) => {
    const b = e.target.closest("[data-value]");
    if (!b) return;
    init();
    if (b.dataset.value === "reset") {
      revision++;
      request = structuredClone(DATA.value_request);
      result = structuredClone(DATA.value_report);
      dirty = false;
      render();
    } else if (!dirty)
      download("DrugTreasury-pilot-value-example.json", {
        request,
        result,
        evidence: "synthetic; caller-entered, not externally verified",
      });
  });
  document.addEventListener("submit", async (e) => {
    if (e.target.id !== "value-form") return;
    e.preventDefault();
    init();
    const form = e.target,
      v = Object.fromEntries(new FormData(form)),
      b = $('[type="submit"]', form),
      error = $(".error", form),
      stamp = revision,
      run = ++serial;
    b.disabled = true;
    error.textContent = "";
    const q = capture(form);
    try {
      const r = await calculate("pilot-value", q);
      if (stamp !== revision || run !== serial || !form.isConnected) return;
      request = q;
      result = r;
      dirty = false;
      render();
      notify("Cycle calculated. Fictional inputs; no clinic savings verified.");
    } catch (err) {
      if (form.isConnected) error.textContent = err.message;
    } finally {
      if (form.isConnected) b.disabled = !engineReady;
    }
  });
  return { page };
})();
