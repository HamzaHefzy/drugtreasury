# DrugTreasury

DrugTreasury helps infusion practices compare drug quotes, check when cash is due, and trace a purchase through the invoice and reimbursement. It starts after a treatment has been selected. [Hamza Zayed](https://github.com/HamzaHefzy) owns and maintains the project.

## Run the example

From a checkout with Python 3.11 or later:

```sh
python3 -m drugtreasury walkthrough
```

The walkthrough runs four fictional examples. It uses the same Python functions as the app and requires no cloud account or third-party Python packages.

| Question | What the example shows |
| --- | --- |
| What can the clinic pay per package? | Quote B clears the downside floor at **$45.44** and misses it by **$0.11** at **$45.45**. |
| Can the clinic pay on time? | A **$110** quote with deferred terms is fundable when a **$100** quote due immediately is out of reach. |
| What should staff investigate? | A **$1,015** quote and **$1,070** invoice differ by **$55**. An issued **$20** credit leaves **$35** open. |
| What was actually collected? | An **$800** payer payment is posted once, even if the remittance is reimported under another filename. |

[Try the examples in your browser](DEMO.md#browser-demo) · [Follow the code](docs/ENGINEERING_CASE_STUDY.md) · [See when the pieces were built](docs/PROJECT_HISTORY.md)

## Follow a workflow

| Area | Where to start |
| --- | --- |
| Quote eligibility, rounded margins, and price ceilings | [Python calculation](drugtreasury/algorithm.py) · [Purchase review fixture](fixtures/purchase_review.json) · [Tests](tests/test_algorithm.py) |
| Shared inventory, supplier capacity, and dated funding | [Allocation search](drugtreasury/portfolio.py) · [Funding constraints](drugtreasury/funding.py) · [Funded purchase guide](FUNDED_PLANNING.md) |
| Quote-to-invoice matching and payment evidence | [Invoice check](INVOICE_VARIANCE.md) · [Contract underpayments](UNDERPAYMENTS.md) · [Rebate tracking](REBATE_TRACKER.md) |
| Local and hosted clinic workspaces | [SQLite setup](CLINIC_WORKSPACES.md) · [React and Supabase application](hosted/README.md) · [Saved reviews](docs/HOSTED_FINANCIAL_REVIEWS.md) |
| Benchmark and quote research | [Reproduce the CMS comparison](docs/ENGINEERING_CASE_STUDY.md#what-the-forecast-experiment-found) · [Supplier quote research](docs/PROBABILISTIC_QUOTE_RESEARCH.md) |

The local API and browser demo use one Python financial engine. The browser runs it through a Pyodide worker. The local workspace stores records in SQLite, while the hosted workspace has its own identities, storage, and Postgres database. [System boundaries](docs/SYSTEM_BOUNDARIES.md) · [API reference](API.md)

## Verify it

```sh
python3 -m unittest discover -s tests -v
python3 -m drugtreasury walkthrough --json
python3 -m drugtreasury web-demo
```

Open [the local purchase review](http://127.0.0.1:8765/demo.html#overview) after starting the server. The interactive calculations load Pyodide from a CDN. The terminal walkthrough and backend calculation tests run offline. [Backend CI](https://github.com/HamzaHefzy/drugtreasury/actions/workflows/test.yml) · [Hosted development and checks](hosted/README.md)

The examples use fictional practice records and public CMS benchmark data. The **$670** modeled purchase cash difference in the sample batch comes with **$0** in verified realized savings. The benchmark and supplier quote experiments are research. Live clinic use requires the checks and approved data handling in the [release checklist](docs/HOSTED_RELEASE_CHECKLIST.md).

[Documentation index](docs/README.md) · [Engineer setup](docs/ENGINEER_START_HERE.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Changelog](CHANGELOG.md)
