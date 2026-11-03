/* Synthetic invoice audit. Financial arithmetic remains in shared Python. */
window.Invoice = (() => {
  let state = null,
    revision = 0,
    run = 0;
  const clone = (x) => structuredClone(x);
  function init() {
    if (!state)
      state = {
        request: clone(DATA.variance_request),
        result: clone(DATA.variance_report),
        checkedRequest: clone(DATA.variance_request),
        dirty: false,
      };
  }
  const fields = [
    "unit_price",
    "freight",
    "fees",
    "unconditional_discount",
    "contingent_rebate",
  ];
  const labels = {
    unit_price: "Price per whole package",
    freight: "Allocated freight",
    fees: "Allocated fees",
    unconditional_discount: "Unconditional discount",
    contingent_rebate: "Contingent rebate · excluded",
  };
  function field(name, label, value, type = "text") {
    return `<div class="form-row"><label for="inv-${name}">${esc(label)}</label><input id="inv-${name}" name="${name}" type="${type}" ${type === "text" ? "" : type === "number" ? 'min="1" max="1000000000" step="1"' : ""} value="${esc(value ?? "")}" ${name === "credit_amount" ? "" : "required"}></div>`;
  }
  const line = (label, value) =>
    `<div class="decision-line"><span>${esc(label)}</span><strong>${value}</strong></div>`;
  function amount(value, currency) {
    return value === null || value === undefined
      ? "—"
      : `${esc(currency)} ${esc(value)}`;
  }
  function result() {
    if (state.dirty)
      return `<section class="panel"><div class="eyebrow">INPUTS CHANGED</div><h2>Check the edited evidence.</h2><p>The previous figures are withheld until these inputs are checked again. No records are saved in this browser.</p></section>`;
    const r = state.result;
    if (!r) return "";
    if (r.status !== "checked")
      return `<section class="panel"><div class="eyebrow">EVIDENCE REVIEW NEEDED</div><h2>No supported discrepancy figure yet.</h2><ul>${(r.issues || []).map((x) => `<li><b>${esc(x.field)}</b>: ${esc(x.message)}</li>`).join("")}</ul><p>Correct the missing evidence or mismatch and run the check again.</p>${audit(r)}</section>`;
    return `<section class="econ-verdict"><div class="eyebrow">SYNTHETIC INVOICE AUDIT</div><h2>Potential discrepancy to investigate</h2><div class="forecast-number">${amount(r.potential_overcharge, r.currency)}</div><p>A positive difference is a review item. It is not savings or a confirmed right to reimbursement.</p></section><section class="panel"><div class="eyebrow">QUOTE → INVOICE → CREDIT</div>${line("Selected expected all-in cost", amount(r.expected_all_in_cost, r.currency))}${line("Invoiced all-in cost", amount(r.invoiced_all_in_cost, r.currency))}${line("Invoice minus expected · signed", amount(r.signed_invoice_minus_expected, r.currency))}${line("Documented issued credit · separate", amount(r.documented_issued_credit, r.currency))}${line("Remaining potential overcharge", amount(r.remaining_potential_overcharge, r.currency))}${line("Credit beyond potential discrepancy", amount(r.credit_exceeding_potential_overcharge, r.currency))}<p>Contingent rebates are excluded. Issued credit is not cash receipt or bank proof. Credits are never added to purchase savings.</p>${audit(r)}</section>`;
  }
  function audit(r) {
    return `<details><summary>Evidence & audit record</summary><p>Source evidence is entered by the caller and has no independent supplier verification. Eligibility is a human attestation for the selected context and purchase date. This fixed example remains synthetic after editing.</p><p>Selected source: ${esc(r.selected_reference || "Missing")}<br>Invoice source: ${esc(r.invoice_reference || "Missing")}</p><p>Input SHA-256</p><div class="source-hash">${esc(r.input_sha256 || "Unavailable")}</div><ul>${(r.limitations || []).map((x) => `<li>${esc(x)}</li>`).join("")}</ul></details>`;
  }
  function page() {
    init();
    const q = state.request,
      s = q.selected,
      i = q.invoice,
      p = q.purchase_eligibility,
      c = q.credits?.[0] || {};
    return (
      heading(
        "Invoice check",
        "Compare the explicitly selected firm quote or order with the matching invoice.",
        `<button class="btn" data-invoice="reset">Reset example</button> <button class="btn" data-invoice="export">Export audit ↓</button>`,
      ) +
      `<div class="econ-context">${badge("SYNTHETIC EXAMPLE · NOT CLINIC EVIDENCE", "amber")}<span>No supplier or bank connection. Inputs stay in memory for this session.</span></div><div class="economics-layout"><section class="panel economics-input"><div class="eyebrow">EXACT PURCHASE CONTEXT</div><div class="evidence-list"><div><b>NDC</b> ${esc(s.ndc)}</div><div><b>Package</b> ${esc(s.package_size)} ${esc(s.package_unit)}</div><div><b>Site</b> ${esc(s.site)}</div><div><b>Supplier</b> ${esc(s.supplier)}</div><div><b>Contract</b> ${esc(s.contract)}</div><div><b>Currency</b> ${esc(s.currency)} · no conversion</div></div><form id="invoice-form">${field("packages", "Whole packages · same on selected evidence and invoice", i.packages, "number")}<div class="form-inline"><div><h3>Selected firm quote / order</h3>${fields.map((k) => field("selected_" + k, labels[k], s[k])).join("")}</div><div><h3>Actual invoice</h3>${fields.map((k) => field("invoice_" + k, labels[k], i[k])).join("")}</div></div><p class="body-note">Use plain nonnegative money strings with at most two decimal places. Freight, fees and discounts are totals allocated to this product line. Enter known zero amounts explicitly. Rebate promises do not reduce either all-in cost.</p><details><summary>Selected evidence & dates</summary>${field("selected_reference", "Selected source reference", s.source_reference)}<div class="form-row"><label for="inv-kind">Selected evidence type</label><select id="inv-kind" name="kind"><option value="firm_quote" ${s.kind === "firm_quote" ? "selected" : ""}>Firm quote</option><option value="order" ${s.kind === "order" ? "selected" : ""}>Order</option></select></div>${field("issued_on", "Selected terms issued on", s.issued_on, "date")}<div class="form-inline">${field("effective_from", "Terms effective from", s.effective_from, "date")}${field("effective_through", "Terms effective through", s.effective_through, "date")}</div><div class="form-inline">${field("tier_min", "Tier minimum packages", s.tier_min_packages, "number")}${field("tier_max", "Tier maximum packages", s.tier_max_packages, "number")}</div></details><details><summary>Invoice evidence & dates</summary>${field("invoice_reference", "Invoice source reference", i.source_reference)}<div class="form-inline">${field("purchase_date", "Purchase date", i.purchase_date, "date")}${field("invoice_date", "Invoice date", i.invoice_date, "date")}</div></details><details open><summary>Purchase eligibility evidence</summary><div class="form-row"><label><input type="checkbox" name="eligible" ${p.eligible ? "checked" : ""}> Evidence supports purchase eligibility for this exact supplier, contract, site and date</label></div>${field("eligibility_reference", "Eligibility source reference", p.source_reference)}${field("eligibility_basis", "Human-reviewed eligibility basis", p.basis)}${field("recorded_at", "Eligibility recorded at · ISO timestamp with timezone", p.recorded_at)}<div class="form-inline">${field("eligibility_from", "Eligibility effective from", p.effective_from, "date")}${field("eligibility_through", "Eligibility effective through", p.effective_through, "date")}</div><p class="body-note">The backend checks dates and required evidence fields. A human must verify the document contents and restrictions; a quoted price alone does not establish freedom to buy.</p></details><details><summary>Optional documented issued credit</summary>${field("credit_amount", "Issued credit amount · blank or zero means none", c.amount || "")}<div class="form-row"><label for="inv-credit_reference">Credit source reference</label><input id="inv-credit_reference" name="credit_reference" value="${esc(c.source_reference || "")}"></div><div class="form-row"><label for="inv-credit_date">Credit issued date</label><input id="inv-credit_date" name="credit_date" type="date" value="${esc(c.date || "")}"></div><p class="body-note">Only an issued credit tied to this invoice and line can count. A requested credit is insufficient; cash receipt is not verified.</p></details><div class="actions"><button type="submit" class="btn primary" data-engine ${engineReady ? "" : "disabled"}>Check invoice evidence</button><p class="econ-dirty" role="status" ${state.dirty ? "" : "hidden"}>Inputs changed. Run the check to refresh the report.</p><div class="error" role="alert"></div></div></form></section><div id="invoice-output" class="economics-output" aria-live="polite">${result()}</div></div>`
    );
  }
  function capture(form) {
    const v = Object.fromEntries(new FormData(form)),
      q = clone(state.request);
    q.evidence_type = "synthetic";
    for (const section of ["selected", "invoice"]) {
      for (const k of fields) q[section][k] = v[section + "_" + k];
      q[section].packages = Number(v.packages);
    }
    Object.assign(q.selected, {
      kind: v.kind,
      source_reference: v.selected_reference,
      issued_on: v.issued_on,
      effective_from: v.effective_from,
      effective_through: v.effective_through,
      tier_min_packages: Number(v.tier_min),
      tier_max_packages: Number(v.tier_max),
    });
    q.selected_reference = v.selected_reference;
    Object.assign(q.invoice, {
      source_reference: v.invoice_reference,
      purchase_date: v.purchase_date,
      invoice_date: v.invoice_date,
    });
    q.purchase_eligibility = {
      eligible: v.eligible === "on",
      source_reference: v.eligibility_reference,
      basis: v.eligibility_basis,
      recorded_at: v.recorded_at,
      effective_from: v.eligibility_from,
      effective_through: v.eligibility_through,
    };
    const credit = v.credit_amount.trim();
    q.credits =
      !credit || /^0+(?:\.0+)?$/.test(credit)
        ? []
        : [
            {
              source_reference: v.credit_reference,
              invoice_reference: v.invoice_reference,
              currency: q.invoice.currency,
              date: v.credit_date,
              status: "issued",
              amount: credit,
            },
          ];
    return q;
  }
  function changed(e) {
    const form = e.target.closest("#invoice-form");
    if (!form) return;
    init();
    state.request = capture(form);
    state.dirty = true;
    revision++;
    form.querySelector(".econ-dirty").hidden = false;
    const output = document.getElementById("invoice-output");
    if (output) output.innerHTML = result();
  }
  document.addEventListener("input", changed);
  document.addEventListener("change", changed);
  document.addEventListener("click", (e) => {
    const button = e.target.closest("[data-invoice]");
    if (!button) return;
    init();
    if (button.dataset.invoice === "reset") {
      revision++;
      run++;
      state = null;
      init();
      render();
      notify("Synthetic invoice example restored.");
    }
    if (button.dataset.invoice === "export") {
      if (state.dirty) {
        notify("Run the check before exporting an audit.");
        return;
      }
      download("DrugTreasury-synthetic-invoice-audit.json", {
        evidence_type: "synthetic",
        request: state.checkedRequest,
        result: state.result,
      });
    }
  });
  document.addEventListener("submit", async (e) => {
    if (e.target.id !== "invoice-form") return;
    e.preventDefault();
    init();
    const form = e.target,
      q = capture(form),
      at = revision,
      id = ++run,
      button = form.querySelector("[type=submit]"),
      error = form.querySelector(".error");
    state.request = q;
    button.disabled = true;
    error.textContent = "";
    try {
      const report = await calculate("invoice-check", q);
      if (id !== run || at !== revision || !form.isConnected) return;
      state.result = report;
      state.checkedRequest = clone(q);
      state.dirty = false;
      render();
      notify(
        report.status === "checked"
          ? "Synthetic invoice check completed."
          : "Evidence needs review; discrepancy figures withheld.",
      );
    } catch (err) {
      if (id === run && at === revision && form.isConnected)
        error.textContent = err.message;
    } finally {
      if (form.isConnected) button.disabled = !engineReady;
    }
  });
  return { page };
})();
