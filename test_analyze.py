from pathlib import Path
import tempfile
import unittest

from analyze import ROOT, build_lines


class PricingAuditTests(unittest.TestCase):
    def setUp(self):
        self.prices = ROOT / "data/prices.csv"
        self.invoices = ROOT / "data/invoices.csv"
        self.lines = build_lines(self.prices, self.invoices)

    def invoice(self, invoice_id, line_id="1"):
        return next(line for line in self.lines
                    if (line["invoice_id"], line["line_id"]) == (invoice_id, line_id))

    def test_half_of_planned_increase_realized(self):
        line = self.invoice("INV-1001")
        self.assertEqual(line["realized_lift_cents"] / line["planned_lift_cents"], 0.5)
        self.assertEqual(line["price_shortfall_cents"], 3000)
        self.assertEqual(line["supplier_cost_impact_cents"], -2000)
        self.assertEqual(line["margin_variance_cents"], -5000)

    def test_margin_variances_reconcile_at_invoice_grain(self):
        for line in self.lines:
            if "effective_on" in line:
                components = sum(line[key] for key in ("billed_price_impact_cents",
                    "discount_impact_cents", "supplier_cost_impact_cents"))
                self.assertEqual(components, line["margin_variance_cents"])

    def test_latest_effective_price_only(self):
        self.assertEqual(self.invoice("INV-1007")["approved_net_price_cents"], 1060)
        self.assertEqual(self.invoice("INV-1012")["approved_net_price_cents"], 1100)

    def test_approved_discount_is_already_in_plan(self):
        approved = self.invoice("INV-1002")
        excess = self.invoice("INV-1017")
        self.assertEqual(approved["price_shortfall_cents"], 0)
        self.assertEqual(excess["billed_price_impact_cents"], 0)
        self.assertEqual(excess["discount_impact_cents"], -1100)

    def test_missing_schedule_excludes_line_from_comparison(self):
        line = self.invoice("INV-1020")
        self.assertEqual(line["exception"], "Missing effective price")
        self.assertNotIn("planned_lift_cents", line)
        self.assertGreater(line["actual_revenue_cents"], 0)

    def test_duplicate_invoice_line_fails(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / "invoices.csv"
            invoices = self.invoices.read_text()
            p.write_text(invoices + invoices.splitlines()[1] + "\n")
            with self.assertRaisesRegex(ValueError, "duplicate invoice-line"):
                build_lines(self.prices, p)


if __name__ == "__main__":
    unittest.main()
