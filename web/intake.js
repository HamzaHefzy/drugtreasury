/* Fictional export mapping; source text stays in memory until explicitly downloaded. */
window.Intake = (() => {
  "use strict";
  const fields = [
    "case_id",
    "quote_id",
    "supplier",
    "ndc",
    "quoted_date",
    "valid_through",
    "available_date",
    "available_packages",
    "landed_cost_per_package",
  ];
  const dates = ["quoted_date", "valid_through", "available_date"];
  let state = null,
    result = null,
    reviewedRequest = null,
    message = "",
    busy = false;
  function reset() {
    const c = DATA.cases[0].case;
    const constants = {
      case_id: c.case_id,
      supplier: "FICTIONAL SUPPLIER C",
      ndc: c.ndc,
      quoted_date: "2026-10-04",
      valid_through: "2026-10-10",
      available_date: "2026-10-08",
      available_packages: "20",
    };
    state = {
      csv: "Offer;Cost\nC;44\n",
      delimiter: ";",
      ignored: "",
      rows: Object.fromEntries(
        fields.map((f) => [
          f,
          {
            mode: ["quote_id", "landed_cost_per_package"].includes(f)
              ? "column"
              : "constant",
            value:
              f === "quote_id"
                ? "Offer"
                : f === "landed_cost_per_package"
                  ? "Cost"
                  : constants[f],
          },
        ]),
      ),
      formats: Object.fromEntries(dates.map((f) => [f, "%Y-%m-%d"])),
    };
    result = null;
    reviewedRequest = null;
    message = "";
  }
  function read(form) {
    state.csv = form.elements.csv.value;
    state.delimiter = form.elements.delimiter.value;
    state.ignored = form.elements.ignored.value;
    for (const f of fields) {
      state.rows[f] = {
        mode: form.elements["mode-" + f].value,
        value: form.elements["value-" + f].value,
      };
      if (dates.includes(f))
        state.formats[f] = form.elements["date-" + f].value;
    }
  }
  function request() {
    const mapping = {
      delimiter: state.delimiter,
      columns: {},
      constants: {},
      ignored_columns: state.ignored.split("\n").filter((x) => x !== ""),
      date_formats: { ...state.formats },
    };
    for (const f of fields) {
      const r = state.rows[f];
      if (r.mode === "constant") mapping.constants[f] = r.value;
      else {
        if (Object.hasOwn(mapping.columns, r.value))
          throw Error(
            "A source header is assigned more than once. Choose distinct exact headers.",
          );
        mapping.columns[r.value] = f;
      }
    }
    return { csv: state.csv, mapping, cases: DATA.cases.map((c) => c.case) };
  }
  function results() {
    if (!result) return "<p>Run a new preview to inspect the next batch.</p>";
    return `<div role="status">${badge(result.can_import ? "Entire batch validated" : "Batch blocked", result.can_import ? "" : "amber")}</div><p>${result.source_row_count} source records read. ${result.can_import ? "Review every normalized value before applying to the fictional workspace." : "No records can be applied. Correct the diagnostics and preview again."}</p>${result.diagnostics.length ? `<ul>${result.diagnostics.map((d) => `<li>${d.source_row === null ? "Batch" : "Source record " + d.source_row}: ${esc(d.message)}</li>`).join("")}</ul>` : ""}<p>Original headers: <code>${esc(JSON.stringify(result.original_headers))}</code></p><div class="intake-scroll"><table><caption>Normalized preview with original source lineage; rows are approved only when the entire batch validates</caption><thead><tr><th>Source record / lines</th>${fields.map((f) => `<th>${esc(f)}</th>`).join("")}</tr></thead><tbody>${result.preview.map((r) => `<tr><th>${r.source_row} / ${r.source_line_start}–${r.source_line_end}</th>${fields.map((f) => `<td>${esc(r.values[f])}</td>`).join("")}</tr>`).join("")}</tbody></table></div><details><summary>All source record lineage</summary><pre>${esc(JSON.stringify(result.source_rows, null, 2))}</pre></details><div class="source-hash">Source SHA-256: ${esc(result.source_sha256 || "unavailable")}<br>Mapping SHA-256: ${esc(result.mapping_sha256 || "unavailable")}${result.normalized_sha256 ? "<br>Normalized SHA-256: " + esc(result.normalized_sha256) : ""}</div><div class="intake-actions"><button class="btn" type="button" data-intake="evidence">Download source, mapping & preview JSON</button>${result.can_import ? '<button class="btn" type="button" data-intake="csv">Download validated CSV</button><button class="btn primary" type="button" data-intake="apply">Apply validated example quotes</button>' : ""}</div>`;
  }
  function page() {
    if (!state) reset();
    return (
      heading(
        "Map an example supplier export",
        "Clinic setup · Fictional browser exercise. Enter example data only.",
      ) +
      `<section class="panel intake-panel"><div class="eyebrow">EXPLICIT MAPPING · NO FILE UPLOAD</div><h2>Keep the original columns. Declare what each means.</h2><p>This example runs in this browser. Use fictional supplier data; do not paste clinic records or patient information. Source text and mapping stay in memory and are included only when you choose a download. Applied example quotes become part of the existing example workspace.</p><form id="intake-form"><fieldset class="intake-fields" ${busy ? "disabled" : ""}><div class="form-row"><label for="intake-csv">Fictional source CSV (maximum 100 KB)</label><textarea id="intake-csv" name="csv" rows="6" required spellcheck="false">${esc(state.csv)}</textarea></div><div class="form-row"><label for="intake-delimiter">Exact delimiter</label><select id="intake-delimiter" name="delimiter">${[
        [";", "Semicolon"],
        [",", "Comma"],
        ["\t", "Tab"],
        ["|", "Pipe"],
      ]
        .map(
          ([v, l]) =>
            `<option value="${esc(v)}" ${v === state.delimiter ? "selected" : ""}>${l}</option>`,
        )
        .join(
          "",
        )}</select></div><p>For each canonical field, choose an exact source header or an explicit constant. Headers are never detected or split here. Every original column must be mapped or explicitly ignored. Prices, NDCs and package counts are never inferred.</p><div class="intake-scroll"><table><caption>Declared source-to-canonical mapping</caption><thead><tr><th>Canonical field</th><th>Value source</th><th>Exact header or constant</th><th>Date format</th></tr></thead><tbody>${fields.map((f) => `<tr><th><label for="intake-value-${f}">${esc(f)}</label></th><td><select name="mode-${f}" aria-label="${esc(f)} value source"><option value="column" ${state.rows[f].mode === "column" ? "selected" : ""}>Source column</option><option value="constant" ${state.rows[f].mode === "constant" ? "selected" : ""}>Constant</option></select></td><td><input id="intake-value-${f}" name="value-${f}" value="${esc(state.rows[f].value)}" required autocomplete="off"></td><td>${dates.includes(f) ? `<select name="date-${f}" aria-label="${esc(f)} explicit date format">${["%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y", "%Y%m%d"].map((fmt) => `<option ${fmt === state.formats[f] ? "selected" : ""}>${fmt}</option>`).join("")}</select>` : "No conversion"}</td></tr>`).join("")}</tbody></table></div><div class="form-row"><label for="intake-ignored">Explicitly ignored original headers (one exact header per line)</label><textarea id="intake-ignored" name="ignored" rows="3" spellcheck="false">${esc(state.ignored)}</textarea></div><div class="intake-actions"><button class="btn primary" type="submit" data-engine ${engineReady && !busy ? "" : "disabled"}>${busy ? "Validating…" : "Preview & validate entire batch"}</button><button class="btn" type="button" data-intake="reset">Reset fictional example</button></div></fieldset></form><p id="intake-message" role="status">${esc(message)}</p></section><section id="intake-output" class="panel evidence-section intake-panel" aria-label="Validation preview">${results()}</section>`
    );
  }
  function dirty() {
    result = null;
    reviewedRequest = null;
    message = "Inputs changed. Preview again before exporting or applying.";
    document
      .querySelectorAll(
        '[data-intake="apply"],[data-intake="csv"],[data-intake="evidence"]',
      )
      .forEach((b) => (b.disabled = true));
    const p = document.getElementById("intake-message");
    if (p) p.textContent = message;
    const output = document.getElementById("intake-output");
    if (output)
      output.innerHTML =
        "<p>Inputs changed. Previous validation is withheld; preview the complete batch again.</p>";
  }
  document.addEventListener("input", (e) => {
    const form = e.target.closest("#intake-form");
    if (form) {
      read(form);
      dirty();
    }
  });
  document.addEventListener("change", (e) => {
    const form = e.target.closest("#intake-form");
    if (form) {
      read(form);
      dirty();
    }
  });
  document.addEventListener("submit", async (e) => {
    if (e.target.id !== "intake-form") return;
    e.preventDefault();
    if (busy) return;
    read(e.target);
    busy = true;
    message =
      "Validating the complete source against the current example cases…";
    result = null;
    reviewedRequest = null;
    render();
    try {
      const submitted = structuredClone(request());
      const preview = await calculate("export-preview", submitted);
      result = preview;
      reviewedRequest = submitted;
      message = preview.can_import
        ? "Preview ready. No quote has been applied."
        : "Batch blocked. No quote has been applied.";
    } catch (err) {
      message = err.message;
    } finally {
      busy = false;
      render();
    }
  });
  function csvDownload(text) {
    const a = document.createElement("a"),
      url = URL.createObjectURL(
        new Blob([text], { type: "text/csv;charset=utf-8" }),
      );
    a.href = url;
    a.download = "DrugTreasury-validated-fictional-quotes.csv";
    a.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }
  document.addEventListener("click", async (e) => {
    const button = e.target.closest("[data-intake]");
    if (!button || busy) return;
    const action = button.dataset.intake;
    if (action === "reset") {
      reset();
      render();
      return;
    }
    if (!result || !reviewedRequest) return;
    if (action === "evidence") {
      download("DrugTreasury-fictional-export-preview.json", {
        data_type: "SYNTHETIC EXAMPLE",
        request: reviewedRequest,
        preview: result,
      });
      return;
    }
    if (!result.can_import) return;
    if (action === "csv") {
      csvDownload(result.normalized_csv);
      return;
    }
    if (action !== "apply") return;
    const normalized = result.normalized_csv;
    busy = true;
    button.disabled = true;
    message = "Revalidating against current example cases…";
    render();
    try {
      const imported = await calculate("import-quotes", {
        csv: normalized,
        cases: DATA.cases.map((c) => c.case),
      });
      const review = await calculate("review", {
        items: imported.cases.map((c) => ({ case: c, baseline_quote_id: "A" })),
      });
      for (const c of DATA.cases) {
        c.case = imported.cases.find((x) => x.case_id === c.id);
        c.report = review.items.find((x) => x.case_id === c.id).report;
      }
      DATA.purchase_review = review;
      result = null;
      reviewedRequest = null;
      message =
        imported.imported_quotes +
        " fictional quotes applied; purchase reviews recalculated. No order placed.";
      notify(message);
    } catch (err) {
      message = err.message;
    } finally {
      busy = false;
      render();
    }
  });
  return { page };
})();
