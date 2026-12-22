"""Match invoices to effective prices and explain revenue and margin variances."""

import argparse
from collections import defaultdict
import csv
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from dashboard import render

ROOT = Path(__file__).resolve().parent
INVOICE_FIELDS = ("invoice_id", "line_id", "invoice_date", "customer", "sku", "units",
                  "billed_price", "discount", "actual_cost")
AUDIT_FIELDS = (*INVOICE_FIELDS, "month", "net_price_cents",
    "actual_revenue_cents", "actual_margin_cents", "product", "effective_on",
    "baseline_price_cents", "approved_net_price_cents", "planned_lift_cents",
    "realized_lift_cents", "price_shortfall_cents", "price_variance_cents",
    "billed_price_impact_cents", "discount_impact_cents", "supplier_cost_impact_cents",
    "planned_margin_cents", "margin_variance_cents", "exception",
)


def rows(path):
    with path.open(newline="", encoding="utf-8-sig") as source:
        yield from csv.DictReader(source)


def cents(value):
    try:
        amount = Decimal(value)
        if amount.is_finite() and amount >= 0 and amount * 100 % 1 == 0:
            return int(amount * 100)
    except (InvalidOperation, TypeError):
        pass
    raise ValueError(f"Expected a nonnegative currency value in cents, got {value!r}")


def read_prices(path):
    prices = defaultdict(list)
    seen = set()
    for row in rows(path):
        key = (row["customer"], row["sku"])
        effective = date.fromisoformat(row["effective_on"])
        if (*key, effective) in seen:
            raise ValueError(f"Duplicate price schedule: {key} effective {effective}")
        seen.add((*key, effective))
        for field in ("baseline_price", "approved_price", "approved_discount", "baseline_cost"):
            row[field] = cents(row[field])
        if row["approved_discount"] > row["approved_price"]:
            raise ValueError(f"Approved discount exceeds price: {key}")
        prices[key].append((effective, row))
    for schedules in prices.values():
        schedules.sort(key=lambda schedule: schedule[0], reverse=True)
    return prices


def build_lines(prices_path, invoices_path):
    prices = read_prices(prices_path)
    seen = set()
    result = []
    for row in rows(invoices_path):
        invoice_key = (row["invoice_id"], row["line_id"])
        if not all(invoice_key) or invoice_key in seen:
            raise ValueError(f"Missing or duplicate invoice-line key: {invoice_key}")
        seen.add(invoice_key)
        invoiced = date.fromisoformat(row["invoice_date"])
        units = int(row["units"])
        billed, discount, actual_cost = (
            cents(row[field]) for field in ("billed_price", "discount", "actual_cost")
        )
        if units <= 0 or discount > billed:
            raise ValueError(f"Expected positive sale quantity and nonnegative net price: {invoice_key}")
        net = billed - discount
        line = dict({key: row[key] for key in INVOICE_FIELDS},
                    units=units, month=invoiced.strftime("%Y-%m"),
                    net_price_cents=net, actual_revenue_cents=net * units,
                    actual_margin_cents=(net - actual_cost) * units)
        active = next(((day, price) for day, price in prices.get((row["customer"], row["sku"]), [])
                       if day <= invoiced), None)
        if active is None:
            line["exception"] = "Missing effective price"
            result.append(line)
            continue

        effective, price = active
        planned_net = price["approved_price"] - price["approved_discount"]
        baseline = price["baseline_price"]
        billed_price_impact = (billed - price["approved_price"]) * units
        discount_impact = (price["approved_discount"] - discount) * units
        supplier_cost_impact = (price["baseline_cost"] - actual_cost) * units
        planned_margin = (planned_net - price["baseline_cost"]) * units
        reasons = []
        if billed < price["approved_price"]:
            reasons.append("Billed below approved price")
        if discount > price["approved_discount"]:
            reasons.append("Discount above approval")
        if actual_cost > price["baseline_cost"]:
            reasons.append("Supplier cost increase")

        line.update(
            product=price["product"], effective_on=effective.isoformat(),
            baseline_price_cents=baseline, approved_net_price_cents=planned_net,
            planned_lift_cents=(planned_net - baseline) * units,
            realized_lift_cents=(net - baseline) * units,
            price_shortfall_cents=max(planned_net - net, 0) * units,
            price_variance_cents=billed_price_impact + discount_impact,
            billed_price_impact_cents=billed_price_impact,
            discount_impact_cents=discount_impact,
            supplier_cost_impact_cents=supplier_cost_impact,
            planned_margin_cents=planned_margin,
            margin_variance_cents=line["actual_margin_cents"] - planned_margin,
            exception=" / ".join(reasons),
        )
        result.append(line)
    return result


def write_audit(lines, path):
    if not lines:
        raise ValueError("Invoice file contains no data")
    with path.open("w", newline="", encoding="utf-8") as destination:
        writer = csv.DictWriter(destination, fieldnames=AUDIT_FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(lines)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--prices", type=Path, default=ROOT / "data/prices.csv")
    parser.add_argument("--invoices", type=Path, default=ROOT / "data/invoices.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "output")
    args = parser.parse_args()
    lines = build_lines(args.prices, args.invoices)
    args.output.mkdir(parents=True, exist_ok=True)
    write_audit(lines, args.output / "invoice_audit.csv")
    (args.output / "dashboard.html").write_text(render(lines), encoding="utf-8")
    print(f"Wrote {len(lines)} invoice lines to {args.output}")


if __name__ == "__main__":
    main()
