# Run DrugTreasury’s fictional examples

## Terminal walkthrough

From a checkout, run:

```sh
python3 -m drugtreasury walkthrough
```

Use `--json` to inspect the quote decision, financing, rejection reasons, invoice input hash, or ledger replay in machine-readable form. The command uses bundled fixtures and a temporary ledger. It works offline and leaves your working directory untouched.

## Browser demo

```sh
python3 -m drugtreasury web-demo
```

Open [the purchase review](http://127.0.0.1:8765/demo.html#overview). Wait for the calculation status in the footer to report that Python is ready before changing inputs. The page loads Pyodide from a CDN. Changes apply to the fictional workspace in your browser.

| Try this | What you should see |
| --- | --- |
| In [Purchase review](http://127.0.0.1:8765/demo.html#overview), select the Ruxience case and open the quote editor. Leave Supplier A at $80/package. Set Supplier B to $45.44 and recalculate, then repeat at $45.45. | At $45.44, the downside contribution after financing rounds to $0.00 and the quote qualifies. At $45.45, it falls to −$0.11 and no current quote qualifies for that case. |
| Refresh and set Supplier A to $40/package on the same case. | The current quote becomes eligible and the modeled batch difference falls from $670 to $320. Verified realized savings remain $0. |
| In [Cash plan](http://127.0.0.1:8765/demo.html#purchasing), use the isolated dated funding example. Start with $0 opening cash and a $120 prior collection. Then try $100 opening cash. | With $0, the $110 quote that is due October 20 is fundable. With $100, the $100 quote due October 5 is fundable. With $0 in both inputs, there is no funded plan. |
| In [Invoice audit](http://127.0.0.1:8765/demo.html#invoice), check the prefilled invoice, then clear the optional issued credit and run the check again. | The starting $35 potential difference returns to $55 when the $20 issued credit is removed. The source documents still require human verification. |

The **Save review** action retains a fictional review in browser storage and associates it with the calculation’s input hash. Editing a quote or collection assumption makes the earlier review inapplicable to the new inputs. Review notes can be exported. Refresh restores the example quotes.

For a full batch funding exercise, start from the original purchase review. The initial two price exceptions prevent a complete plan. Change Orencia B to $900/package and Benlysta B to $545/package. The batch then needs $8,580 in purchase cash. With a $1,000 reserve, the example is fundable with $10,000 opening cash and blocked with $8,000.

## Reproduce one result at a time

```sh
python3 -m drugtreasury purchase-review fixtures/purchase_review.json
python3 -m drugtreasury plan-portfolio fixtures/funded_portfolio.json
python3 -m drugtreasury invoice-check fixtures/variance_demo.json
python3 -m drugtreasury showcase /tmp/drugtreasury-showcase
python3 -m drugtreasury build-demo /tmp/drugtreasury-demo
```

The backend showcase includes the shared-budget optimization, journal balance, remittance replay, and alert when a quote deteriorates. It writes its own SQLite ledger and JSON report to the specified directory. Use a fresh output directory to see the initial alert before duplicate suppression.

The static build packages the fictional inputs, public benchmark snapshots, and executed Python modules. Their hashes are recorded in the generated engine manifest. [Engineering case study](docs/ENGINEERING_CASE_STUDY.md) · [Source boundaries](docs/SYSTEM_BOUNDARIES.md)
