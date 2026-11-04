/* Recovery review examples. Python owns every amount, reconciliation and deadline rule. */
window.Recovery = (() => {
  const states = new Map();
  const kinds = {
    underpayments: {
      request: "underpayment_request", report: "underpayment_report", op: "underpayment-review",
      title: "Contract underpayments", description: "Find allowed-amount exceptions worth a closer look.",
    },
    rebates: {
      request: "rebate_request", report: "rebate_report", op: "rebate-review",
      title: "Rebate follow-through", description: "Keep an earned opportunity moving without confusing it with cash.",
    },
  };
  function state(kind) {
    if (!states.has(kind)) {
      const config = kinds[kind];
      const request = structuredClone(DATA[config.request]);
      request.evidence_type = "synthetic";
      const result = structuredClone(DATA[config.report]);
      states.set(kind, { request, result, raw: JSON.stringify(request, null, 2),
        dirty: result?.evidence_type !== "synthetic", revision: 0, serial: 0,
        pending: false, advanced: false, selected: "0", error: "" });
    }
    return states.get(kind);
  }
  const money = (value) => value === null || value === undefined ? "Withheld" : usd(value);
  const readable = (value) => String(value || "").replaceAll("_", " ");
  const pair = (label, value) => `<div class="recovery-pair"><span>${esc(label)}</span><strong>${value}</strong></div>`;
  function field(name, label, value, type = "text", disabled = false) {
    return `<div class="form-row"><label for="recovery-${name}">${esc(label)}</label><input id="recovery-${name}" name="${name}" type="${type}" ${type === "text" ? 'inputmode="decimal"' : ""} value="${esc(value ?? "")}" ${disabled ? "disabled" : "required"}></div>`;
  }
  function selectedLine(s) {
    return s.request.lines?.[s.selected] || s.request.lines?.[0];
  }
  function guided(kind, s) {
    if (kind === "underpayments") {
      const line = selectedLine(s);
      if (!line) return `<p>No line is available. Reset the example or enter a full request below.</p>`;
      return `${field("as_of", "Review as of", s.request.as_of, "date")}
        <div class="form-row"><label for="recovery-line">Example line</label><select id="recovery-line" name="selected">${s.request.lines.map((row, index) => `<option value="${index}" ${String(index) === s.selected ? "selected" : ""}>${esc(row.claim_id)} · line ${esc(row.line_id)}</option>`).join("")}</select></div>
        <p class="recovery-context">${esc(line.service_code)} · ${esc(line.units)} ${esc(line.billing_unit)}<br>${esc(line.plan_id)} / ${esc(line.network_id)}</p>
        ${field("expected", "Documented contract allowed total ($)", line.contract?.expected_allowed, "text", !line.contract)}
        ${field("allowed", "Final adjudicated allowed total ($)", line.adjudication?.allowed_amount)}
        <div class="form-inline">${field("paid", "Payer-reported paid ($)", line.adjudication?.payer_paid)}${field("pr", "Patient responsibility ($)", line.adjudication?.patient_responsibility)}</div>
        <p class="body-note">Totals apply to the same entered service units. Patient responsibility stays separate. The example’s single PR adjustment follows the PR input; Python checks that the allowed total still reconciles.</p>
        ${!line.contract ? '<div class="recovery-note">This line has no contract evidence. A typed amount cannot replace a documented contract; use the full request only when all required context is available.</div>' : ""}`;
    }
    const program = s.request.programs?.[0], purchase = program?.purchases?.[0], tier = program?.tiers?.[0];
    if (!program) return `<p>No program is available. Reset the example or enter a full request below.</p>`;
    return `${field("as_of", "Review as of", s.request.as_of_date, "date")}
      <p class="recovery-context">Editing ${esc(program.rebate_id)}<br>NDC ${esc(program.ndc)} · ${esc(program.units_per_package)} ${esc(program.package_unit)} per package</p>
      ${field("packages", "Paid packages · first purchase", purchase?.paid_packages, "text", !purchase)}
      ${field("rate", `First tier rate · ${readable(tier?.method)} ($)`, tier?.rate, "text", !tier)}
      ${field("deadline", "Documented contract filing date", program.deadline, "date")}
      <label class="checklist-row"><input name="eligible" type="checkbox" ${program.eligibility_confirmed && purchase?.eligible ? "checked" : ""}><span>Eligibility confirmed for this exact site, contract and period</span></label>
      <p class="body-note">Only the first program changes here. Its paid-purchase, tier and deadline sources remain the original fictional references. Unconfirmed eligibility withholds potential. A filing date does not create an extension or entitlement.</p>`;
  }
  function source(label, object, referenceKey = "source") {
    if (!object) return `<div class="recovery-source"><b>${esc(label)}</b><span>Evidence missing</span></div>`;
    return `<div class="recovery-source"><b>${esc(label)}</b><span>${esc(object[referenceKey] || "No source reference")}</span>${object.source_sha256 ? `<code>${esc(object.source_sha256)}</code>` : ""}</div>`;
  }
  function underpaymentDetails(row, original) {
    const actual = original?.adjudication;
    return `<details class="recovery-evidence"><summary>Allowed amounts, adjustments & source evidence</summary>
      ${pair("Contract allowed total", money(row.contract_allowed))}${pair("Adjudicated allowed total", money(row.adjudicated_allowed))}
      ${pair("Subsequent documented allowed increase", money(row.documented_allowed_increase))}
      ${pair("Remaining potential allowed exception", money(row.potential_underpayment))}
      <div class="recovery-separate">${pair("Payer-reported paid · bank unconfirmed", money(row.payer_reported_paid_bank_unconfirmed))}${pair("Patient responsibility · separate", money(row.patient_responsibility))}</div>
      <p>${esc(original?.payer_id)} · ${esc(original?.plan_id)} · ${esc(original?.network_id)}<br>${esc(original?.site_id)} · service ${esc(original?.service_date)} · ${esc(original?.service_code)} · modifiers ${esc(original?.modifiers?.join(", ") || "none entered")}</p>
      <p>ERA service-line pointer ${esc(actual?.source_line_reference || "missing")}<br>Adjudication version ${esc(actual?.version || "missing")} · ${esc(actual?.status || "unknown")} · known ${esc(actual?.known_on || "unknown")}. Contract basis: ${esc(readable(original?.contract?.rate_basis || "missing"))}.</p>
      ${source("Contract", original?.contract)}${source("Final adjudication", actual)}${source("Filing clause", original?.filing_deadline)}
      ${(original?.subsequent_adjustments || []).map((adjustment) => source("Subsequent allowed correction", adjustment)).join("")}
      ${actual?.cas?.length ? `<h4>Entered remittance adjustments</h4><ul class="recovery-list">${actual.cas.map((entry) => `<li>${esc(entry.group)} / ${esc(entry.reason)} · ${money(entry.amount)} · ${esc(readable(entry.scope))}</li>`).join("")}</ul>` : ""}
      <div class="source-hash">Entered line SHA-256 ${esc(row.evidence_sha256)}</div>
    </details>`;
  }
  function underpaymentOutput(s) {
    const report = s.result;
    return `<section class="panel recovery-summary"><div><div class="eyebrow">CONTRACT ALLOWED EXCEPTIONS</div><h2>${money(report.potential_underpayment)}</h2><p>Potential allowed shortfalls after documented corrections.</p></div><div class="recovery-summary-context"><strong>${esc(report.comparable_line_count)} of ${esc(report.line_count)} lines comparable</strong><span>${esc(report.manual_review_count)} need evidence review. No verified collections or realized savings.</span></div></section>
      <section class="panel recovery-queue"><div class="recovery-section-title"><div><div class="eyebrow">WORK QUEUE</div><h2>Resolve the evidence, then decide.</h2></div><span>As of ${esc(report.as_of)}</span></div>
      ${(report.exception_queue || []).map((row) => {
        const original = s.request.lines.find((line) => line.claim_id === row.claim_id && line.line_id === row.line_id);
        const manual = row.status === "manual_review";
        return `<article class="recovery-card"><div class="recovery-card-top"><div><div class="eyebrow">${manual ? "EVIDENCE REVIEW" : "ALLOWED-AMOUNT EXCEPTION"}</div><h3>${esc(row.claim_id)}</h3><p>Line ${esc(row.line_id)} · ${esc(original?.service_code || "Service context missing")}</p></div><div class="recovery-card-amount">${money(row.potential_underpayment)}<small>${manual ? "No automatic monetary conclusion" : "Potential · not collected"}</small></div></div>
          <div class="recovery-deadline">${esc(row.deadline_priority === "overdue" ? "Past entered filing date" : row.deadline_priority === "near" ? "Filing date approaching" : row.deadline_priority === "routine" ? "Documented filing date" : "Filing evidence needed")}<strong>${esc(row.filing_deadline || "Not supported")}</strong></div>
          <div class="recovery-next"><b>Next step</b><p>${manual ? "Attach or reconcile the missing evidence before treating this line as an exception." : "Compare the contract clause with the final service-line allowance and the later correction. Confirm the filing route with the practice before taking action."}</p></div>
          ${row.reasons?.length ? `<ul class="recovery-list">${row.reasons.map((reason) => `<li>${esc(readable(reason))}</li>`).join("")}</ul>` : ""}
          ${underpaymentDetails(row, original)}</article>`;
      }).join("") || '<div class="recovery-empty"><h3>No supported exception in this request.</h3><p>This does not establish that every claim was correctly paid; it reflects only the evidence supplied.</p></div>'}
      <details class="recovery-evidence"><summary>Lines without an allowed shortfall</summary>${report.lines.filter((row) => row.status === "no_allowed_shortfall").map((row) => `<div class="recovery-clear"><b>${esc(row.claim_id)} · line ${esc(row.line_id)}</b><span>No allowed shortfall. Patient responsibility ${money(row.patient_responsibility)} is separate.</span>${underpaymentDetails(row, s.request.lines.find((line) => line.claim_id === row.claim_id && line.line_id === row.line_id))}</div>`).join("") || '<p>No comparable clear lines.</p>'}</details>
      <div class="source-hash">Checked input SHA-256 ${esc(report.input_sha256)}</div></section>`;
  }
  function rebateOutput(s) {
    const report = s.result, totals = report.totals;
    return `<section class="panel recovery-summary"><div><div class="eyebrow">SUPPORTED PROGRAM ESTIMATES</div><h2>${money(totals.potential_earned_amount)}</h2><p>Earned potential. No booked accrual, bank receipt or savings claim.</p></div><div class="recovery-summary-context"><strong>${esc(totals.programs_withheld)} program potentials withheld</strong><span>Claimed, issued and received are overlapping lifecycle views. They are never added together.</span></div></section>
      <section class="panel recovery-lifecycle"><h2>Follow the evidence through.</h2>${pair("Documented claimed amount", money(totals.documented_claimed_amount))}${pair("Documented issued credits", money(totals.documented_issued_amount))}${pair("Entered receipts · bank unconfirmed", money(totals.entered_received_amount))}<p>These are separate views of the same programs, not three sources of incremental value.</p></section>
      <section class="panel recovery-queue"><div class="recovery-section-title"><div><div class="eyebrow">PROGRAM FOLLOW-THROUGH</div><h2>What needs attention next?</h2></div><span>As of ${esc(report.as_of_date)}</span></div>${report.programs.map((row) => {
        const original = s.request.programs.find((program) => program.rebate_id === row.rebate_id);
        return `<article class="recovery-card"><div class="recovery-card-top"><div><div class="eyebrow">${esc(readable(row.administrative_state))}</div><h3>${esc(row.rebate_id)}</h3><p>${esc(row.context?.site)} · NDC ${esc(row.context?.ndc)}</p></div><div class="recovery-card-amount">${money(row.potential_earned_amount)}<small>${row.potential_earned_amount === null ? "Eligibility or terms unresolved" : "Entered earned potential"}</small></div></div>
          <div class="recovery-deadline">Entered filing date<strong>${esc(row.deadline)}</strong></div>
          <div class="recovery-next"><b>Next step</b><p>${row.actions?.length ? "Review the source documents for the follow-ups below. This workspace does not file a claim or contact a supplier." : "Retain the program documents and reconcile any later claim, credit and receipt to the same identities."}</p></div>
          ${row.actions?.length ? `<ul class="recovery-list">${row.actions.map((action) => `<li><strong>${esc(readable(action.code))}</strong> — ${esc(action.detail)}</li>`).join("")}</ul>` : ""}
          <details class="recovery-evidence"><summary>Program amounts & original evidence</summary>
            ${pair("Eligible paid packages", esc(row.qualifying_paid_packages ?? "Withheld"))}${pair("Qualifying paid spend", money(row.qualifying_paid_spend))}${pair("Earned potential", money(row.potential_earned_amount))}
            <div class="recovery-separate">${pair("Claimed", money(row.documented_claimed_amount))}${pair("Issued", money(row.documented_issued_amount))}${pair("Entered received · bank unconfirmed", money(row.entered_received_amount))}</div>
            <p>Period ${esc(original?.period_start)} through ${esc(original?.period_end)} · ${esc(original?.supplier)}<br>Contract ${esc(original?.contract_id)} · ${esc(original?.units_per_package)} ${esc(original?.package_unit)} per package · ${esc(original?.currency)}</p>
            ${source("Contract terms", original, "contract_source")}${source("Eligibility", original, "eligibility_source")}${source("Filing date", original, "deadline_source")}
            ${(original?.purchases || []).map((purchase) => `${source("Paid purchase", purchase, "source_reference")}${source("Payment evidence", purchase, "payment_source")}`).join("")}
            ${original?.claim ? source("Claim submission", original.claim, "source_reference") : '<p>No claim submission entered.</p>'}
            ${(original?.credits || []).map((credit) => source("Issued credit", credit, "source_reference")).join("")}${(original?.receipts || []).map((receipt) => source("Entered receipt · not bank proof", receipt, "source_reference")).join("")}
          </details></article>`;
      }).join("")}<div class="source-hash">Checked input SHA-256 ${esc(report.input_sha256)}</div></section>`;
  }
  function output(kind, s) {
    if (s.dirty || s.pending || !s.result) return `<section class="panel recovery-empty" role="status"><div class="eyebrow">${s.pending ? "CHECKING ENTERED EVIDENCE" : "UNCHECKED DRAFT"}</div><h2>${s.pending ? "Rebuilding this review." : "Recalculate to refresh the queue."}</h2><p>Earlier amounts and exports are withheld while the request is changed or unchecked. Source evidence and unsupported cases are checked by the shared Python engine.</p></section>`;
    return kind === "underpayments" ? underpaymentOutput(s) : rebateOutput(s);
  }
  function page(kind) {
    if (!kinds[kind]) return "";
    const s = state(kind), config = kinds[kind];
    // A newly rendered form cannot receive an old form's in-flight response.
    if (s.pending) { s.serial++; s.pending = false; s.dirty = true; }
    return `<div class="recovery-workbench">${heading(config.title, config.description, `<button class="btn" data-recovery="export" data-kind="${kind}" ${s.dirty || s.pending ? "disabled" : ""}>Export checked review ↓</button>`)}
      <div class="recovery-example"><b>Synthetic review workspace</b><span>Fictional examples only. No patient records, filing, supplier contact or verified recovery.</span></div>
      <div class="recovery-layout"><section class="panel recovery-input"><div class="eyebrow">TEST THE EXAMPLE</div><h2>Keep the comparison explicit.</h2><form id="recovery-form" data-kind="${kind}">
        <fieldset class="recovery-guided" aria-label="Guided example inputs" ${s.advanced ? "disabled" : ""}>${guided(kind, s)}</fieldset>
        <details class="recovery-advanced" ${s.advanced ? "open" : ""}><summary>Advanced · full example request</summary><p>For multiple lines or complete source context, edit the full request. This replaces the guided inputs for the next check. All browser requests are marked synthetic.</p><label class="checklist-row"><input name="use_advanced" type="checkbox" ${s.advanced ? "checked" : ""}><span>Use the full request below</span></label><label for="recovery-request">Example request JSON</label><textarea id="recovery-request" name="advanced_request" spellcheck="false">${esc(s.raw)}</textarea></details>
        <div class="actions"><button class="btn primary" data-engine type="submit" ${!engineReady || s.pending ? "disabled" : ""}>Check ${kind === "underpayments" ? "allowed amounts" : "rebate evidence"}</button><button class="btn" type="button" data-recovery="reset" data-kind="${kind}">Reset example</button></div>
        <p class="body-note" data-recovery-status role="status">${s.dirty ? "Draft changed. Recalculate before using the result." : "All evidence is entered, not externally verified."}</p><div class="error" role="alert">${esc(s.error)}</div>
      </form></section><div id="recovery-output" class="recovery-output" aria-live="polite">${output(kind, s)}</div></div>
      <p class="recovery-footer">Use clinic-controlled source documents and a historical register for real reviews. A complete-looking example is not evidence of entitlement, collections or market validation.</p></div>`;
  }
  function capture(form, kind, s) {
    const values = Object.fromEntries(new FormData(form));
    s.advanced = Boolean(values.use_advanced);
    s.raw = values.advanced_request ?? s.raw;
    let q;
    if (s.advanced) {
      q = JSON.parse(s.raw);
      if (!q || Array.isArray(q) || typeof q !== "object") throw Error("The full request must be a JSON object.");
    } else {
      q = structuredClone(s.request);
      if (kind === "underpayments") {
        q.as_of = values.as_of;
        const line = q.lines?.[s.selected] || q.lines?.[0];
        if (line) {
          if (line.contract) line.contract.expected_allowed = values.expected;
          if (line.adjudication) {
            line.adjudication.allowed_amount = values.allowed;
            line.adjudication.payer_paid = values.paid;
            line.adjudication.patient_responsibility = values.pr;
            const pr = (line.adjudication.cas || []).filter((entry) => entry.group === "PR" && entry.scope === "within_allowed");
            if (pr.length === 1) pr[0].amount = values.pr;
          }
        }
      } else {
        q.as_of_date = values.as_of;
        const program = q.programs?.[0];
        if (program) {
          if (program.purchases?.[0]) {
            program.purchases[0].paid_packages = values.packages;
            program.purchases[0].eligible = Boolean(values.eligible);
          }
          if (program.tiers?.[0]) program.tiers[0].rate = values.rate;
          program.eligibility_confirmed = Boolean(values.eligible);
          program.deadline = values.deadline;
        }
      }
    }
    q.evidence_type = "synthetic";
    if (!s.advanced) {
      s.raw = JSON.stringify(q, null, 2);
      form.elements.advanced_request.value = s.raw;
    }
    return q;
  }
  function paint(kind, s, form) {
    const target = document.querySelector("#recovery-output");
    if (target) target.innerHTML = output(kind, s);
    document.querySelectorAll('[data-recovery="export"]').forEach((button) => { button.disabled = s.dirty || s.pending; });
    if (form?.isConnected) {
      form.querySelector("[data-recovery-status]").textContent = s.pending ? "Checking this request…" : s.dirty ? "Draft changed. Recalculate before using the result." : "All evidence is entered, not externally verified.";
      form.querySelector(".error").textContent = s.error;
    }
  }
  document.addEventListener("input", (event) => {
    const form = event.target.closest("#recovery-form");
    if (!form) return;
    const kind = form.dataset.kind, s = state(kind);
    if (event.target.name === "selected") {
      s.selected = event.target.value;
      render();
      return;
    }
    s.dirty = true;
    s.revision++;
    if (event.target.name === "use_advanced") {
      s.advanced = event.target.checked;
      s.raw = form.elements.advanced_request.value;
      try {
        const request = JSON.parse(s.raw);
        if (!request || Array.isArray(request) || typeof request !== "object") throw Error("The full request must be a JSON object.");
        request.evidence_type = "synthetic";
        s.request = request;
        s.error = "";
      } catch (error) { s.error = error.message; }
      render();
      return;
    }
    try { s.request = capture(form, kind, s); s.error = ""; }
    catch (error) { s.error = error.message; }
    paint(kind, s, form);
  });
  document.addEventListener("click", (event) => {
    const button = event.target.closest("[data-recovery]");
    if (!button) return;
    const kind = button.dataset.kind, s = state(kind);
    if (button.dataset.recovery === "reset") {
      s.revision++;
      s.serial++;
      states.delete(kind);
      render();
    } else if (!s.dirty && !s.pending && s.result) {
      download(`DrugTreasury-${kind}-synthetic-review.json`, { request: s.request, result: s.result,
        evidence: "Synthetic example; caller-entered source evidence, not externally verified. No collections or savings claimed." });
    }
  });
  document.addEventListener("submit", async (event) => {
    if (event.target.id !== "recovery-form") return;
    event.preventDefault();
    const form = event.target, kind = form.dataset.kind, s = state(kind);
    s.dirty = true;
    s.error = "";
    let request;
    try { request = capture(form, kind, s); }
    catch (error) { s.error = error.message; paint(kind, s, form); return; }
    const revision = s.revision, run = ++s.serial;
    s.pending = true;
    form.querySelector('[type="submit"]').disabled = true;
    paint(kind, s, form);
    try {
      const result = await calculate(kinds[kind].op, request);
      if (revision !== s.revision || run !== s.serial || !form.isConnected || states.get(kind) !== s) return;
      s.request = request;
      s.result = result;
      s.raw = JSON.stringify(request, null, 2);
      s.dirty = false;
      s.pending = false;
      render();
      notify("Example checked. Potential and entered lifecycle amounts are not verified recovery.");
    } catch (error) {
      if (revision === s.revision && run === s.serial && form.isConnected) s.error = error.message;
    } finally {
      if (run === s.serial) s.pending = false;
      if (form.isConnected) {
        form.querySelector('[type="submit"]').disabled = !engineReady;
        paint(kind, s, form);
      }
    }
  });
  return { page };
})();
