import unittest

from validate import validate


def invoice(**changes):
    """A small invoice that passes every check; tests change one thing at a time."""
    inv = {
        "vendor_name": "Example Supplies Ltd", "vendor_tax_id": "GB 123 4567 89",
        "invoice_number": "INV-1", "invoice_date": "2026-03-14", "due_date": "2026-04-13", "currency": "GBP",
        "line_items": [
            {"description": "Widget", "quantity": 2, "unit_price": 10.0, "amount": 20.0},
            {"description": "Consulting", "quantity": 1.5, "unit_price": 40.0, "amount": 60.0},
        ],
        "subtotal": 80.0, "discount": 0, "tax_rate": 20, "tax_amount": 16.0, "total": 96.0,
    }
    inv.update(changes)
    return inv


class ValidateTest(unittest.TestCase):
    def assertIssue(self, inv, text):
        issues = validate(inv)
        self.assertTrue(any(text in i for i in issues), f"{text!r} not in {issues}")

    def test_clean_invoice_passes(self):
        self.assertEqual(validate(invoice()), [])

    def test_line_items_not_adding_up_to_subtotal(self):
        self.assertIssue(invoice(subtotal=90.0, tax_amount=18.0, total=108.0),
                         "line items add up to 80.00, but the subtotal is 90.00")

    def test_total_mismatch(self):
        self.assertIssue(invoice(total=100.0), "but the total is 100.00")

    def test_discount_is_taken_off_before_tax(self):
        self.assertEqual(validate(invoice(discount=8.0, tax_amount=14.4, total=86.4)), [])

    def test_one_cent_rounding_is_accepted_two_cents_is_not(self):
        self.assertEqual(validate(invoice(total=96.01)), [])
        self.assertIssue(invoice(total=96.02), "but the total is 96.02")

    def test_missing_discount_and_tax_count_as_zero(self):
        self.assertEqual(validate(invoice(discount=None, tax_amount=None, tax_rate=None, total=80.0)), [])

    def test_missing_invoice_date(self):
        self.assertEqual(validate(invoice(invoice_date=None)), ["missing invoice_date"])

    def test_invalid_dates(self):
        self.assertIssue(invoice(invoice_date="14/03/2026"), "invoice_date is not a valid YYYY-MM-DD date")
        self.assertIssue(invoice(due_date="2026-02-30"), "due_date is not a valid YYYY-MM-DD date")

    def test_due_date_before_invoice_date(self):
        self.assertIssue(invoice(due_date="2026-03-01"), "due_date is before invoice_date")

    def test_currency_must_be_iso_4217(self):
        self.assertEqual(validate(invoice(currency="INR")), [])
        self.assertIssue(invoice(currency="£"), "is not an ISO 4217 code")
        self.assertIssue(invoice(currency="XYZ"), "is not an ISO 4217 code")

    def test_required_fields(self):
        issues = validate(invoice(vendor_name="", invoice_number=None, total=None))
        self.assertIn("missing vendor_name", issues)
        self.assertIn("missing invoice_number", issues)
        self.assertIn("missing total", issues)
        self.assertIssue(invoice(line_items=[]), "no line items")

    def test_quantity_times_unit_price(self):
        items = invoice()["line_items"]
        items[0]["amount"] = 25.0
        self.assertIssue(invoice(line_items=items, subtotal=85.0, tax_amount=17.0, total=102.0),
                         "line 1: 2 x 10 = 20.00, but the amount is 25.00")

    def test_rounded_unit_price_is_tolerated(self):
        # 3 x 33.33 printed, amount 100.00: the real unit price was 33.333...
        items = [{"description": "Retainer", "quantity": 3, "unit_price": 33.33, "amount": 100.0}]
        self.assertEqual(validate(invoice(line_items=items, subtotal=100.0, tax_amount=20.0, total=120.0)), [])

    def test_numbers_as_strings_are_flagged(self):
        self.assertIssue(invoice(total="96.00"), "total is not a number")
        items = invoice()["line_items"]
        items[1]["amount"] = "60,00"
        self.assertIssue(invoice(line_items=items), "line 2: amount is not a number")


if __name__ == "__main__":
    unittest.main()
