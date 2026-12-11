"""Run the bundled fictional cases through the same functions as the product."""

import json
from copy import deepcopy
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory

from .algorithm import evaluate
from .invoice_variance import check_invoice
from .opportunities import review_batch
from .portfolio import plan_portfolio
from .showcase import showcase


def _quote_at_price(case, quote_id, price):
    scenario = deepcopy(case)
    offer = next(quote for quote in scenario["quotes"] if quote["quote_id"] == quote_id)
    offer["landed_cost_per_package"] = price
    result = evaluate(scenario)
    row = next(quote for quote in result["quotes"] if quote["quote_id"] == quote_id)
    return {"price_per_package": price, **row}


def _funding_scenario(request, opening_cash, prior_receipt):
    scenario = deepcopy(request)
    funding = scenario["funding"]
    funding["opening_cash"] = opening_cash
    funding["receipts"][0].update(
        base_expected_cash=prior_receipt, downside_expected_cash=prior_receipt
    )
    result = plan_portfolio(scenario)
    quote_ids = [
        item["resource_id"].removeprefix("quote:")
        for row in result["plan"] or []
        for item in row["allocations"]
        if item["resource_id"].startswith("quote:")
    ]
    return {
        "opening_cash": opening_cash,
        "prior_receipt": prior_receipt,
        "status": result["status"],
        "quote_ids": quote_ids,
        "purchase_cash": result.get("purchase_cash"),
    }


def run_walkthrough(fixtures):
    fixtures = Path(fixtures)
    purchase_request = json.loads((fixtures / "purchase_review.json").read_text(encoding="utf-8"))
    funding_request = json.loads((fixtures / "funded_portfolio.json").read_text(encoding="utf-8"))
    invoice_request = json.loads((fixtures / "variance_demo.json").read_text(encoding="utf-8"))

    batch = review_batch(purchase_request)
    first_case = purchase_request["items"][0]["case"]
    first_review = batch["items"][0]
    candidate = first_review["candidate_quote_id"]
    ceiling = first_review["max_landed_cost_per_package"]
    if candidate is None or ceiling is None:
        raise ValueError("The bundled purchase example needs a candidate and a financial ceiling")
    price = next(
        quote["landed_cost_per_package"]
        for quote in first_case["quotes"]
        if quote["quote_id"] == candidate
    )
    penny_over = format(Decimal(ceiling) + Decimal("0.01"), ".2f")

    # The backend showcase uses a ledger on disk. Give each run a fresh temp
    # directory so prior posts cannot affect the result or touch a user ledger.
    with TemporaryDirectory(prefix="drugtreasury-walkthrough-") as directory:
        ledger = showcase(directory, fixtures)
        ledger.pop("output_dir")

    return {
        "evidence_type": "synthetic",
        "purchase_review": {
            "cases": len(batch["items"]),
            "modeled_purchase_cash_difference": batch["modeled_purchase_cash_difference"],
            "verified_realized_savings": batch["verified_realized_savings"],
            "needs_new_quote": batch["needs_new_quote"],
            "case_id": first_case["case_id"],
            "quote_id": candidate,
            "ceiling": ceiling,
            "price_scenarios": [
                _quote_at_price(first_case, candidate, offer)
                for offer in (format(Decimal(price), ".2f"), ceiling, penny_over)
            ],
        },
        "funding_scenarios": [
            _funding_scenario(funding_request, opening, receipt)
            for opening, receipt in (("0.00", "120.00"), ("100.00", "120.00"), ("0.00", "0.00"))
        ],
        "invoice_review": check_invoice(invoice_request),
        "ledger_check": ledger,
    }


def render_walkthrough(report):
    purchase = report["purchase_review"]
    invoice = report["invoice_review"]
    ledger = report["ledger_check"]
    lines = [
        "DrugTreasury walkthrough (fictional inputs)",
        "",
        f"Purchase review | {purchase['cases']} cases, {purchase['needs_new_quote']} need a new quote",
        f"  Modeled purchase cash difference ${purchase['modeled_purchase_cash_difference']}",
        f"  Verified realized savings ${purchase['verified_realized_savings']}",
        f"  {purchase['case_id']}, quote {purchase['quote_id']} | ceiling ${purchase['ceiling']} per package",
    ]
    for row in purchase["price_scenarios"]:
        outcome = "eligible" if row["eligible"] else ", ".join(row["reasons"])
        lines.append(f"    ${row['price_per_package']} per package | "
                     f"downside contribution USD {row['downside_economic_contribution']} | {outcome}")

    lines.extend(["", "Dated funding | change the cash available before the invoice is due"])
    for row in report["funding_scenarios"]:
        selected = ", ".join(row["quote_ids"])
        outcome = f"{selected} for ${row['purchase_cash']}" if selected else "no funded plan"
        lines.append(f"  ${row['opening_cash']} opening cash + ${row['prior_receipt']} later receipt → {outcome}")

    lines.extend([
        "",
        f"Invoice review | ${invoice['signed_invoice_minus_expected']} above the selected quote",
        f"  ${invoice['documented_issued_credit']} issued credit · "
        f"${invoice['remaining_potential_overcharge']} remaining to investigate",
        "",
        f"Ledger replay | payer-cash contribution USD {ledger['payer_cash_contribution']}",
        f"  Duplicate remittance suppressed · {ledger['renamed_remittance_deduplicated']}",
        f"  Journal imbalance · {ledger['journal_balance_cents']} cents",
    ])
    return "\n".join(lines)
