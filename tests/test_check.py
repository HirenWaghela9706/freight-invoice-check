import unittest
from decimal import Decimal
from invoice_check.check import check

CARD = dict(forwarder="F", origin="A", destination="B", mode="road", unit="kg", rate_per_kg="0.20", min_charge="100", currency="EUR",
            valid_from="2026-01-01", valid_to="2026-12-31")
SHIP = dict(shipment_id="S1", forwarder="F", origin="A", destination="B", mode="road", chargeable_kg="1000", ship_date="2026-06-01")
INV = dict(invoice_id="I1", forwarder="F", shipment_id="S1", charge_type="freight", amount="200.00", currency="EUR", invoice_date="2026-06-15")


def run(inv=None, ship=None, cards=None, extra=()):
    return check(cards or [CARD], [ship or SHIP], [inv or INV, *extra])


class Checks(unittest.TestCase):
    def test_clean_line_passes(self):
        self.assertEqual(run(), [])

    def test_within_one_percent_passes(self):
        self.assertEqual(run({**INV, "amount": "201.50"}), [])

    def test_overbilled(self):
        f = run({**INV, "amount": "230.00"})
        self.assertEqual([x.issue for x in f], ["RATE_MISMATCH"])
        self.assertEqual(f[0].difference, Decimal("30.00"))

    def test_minimum_charge_applies(self):
        s = {**SHIP, "chargeable_kg": "100"}          # 100 kg x 0.20 = 20, minimum is 100
        self.assertEqual(run({**INV, "amount": "100.00"}, ship=s), [])
        self.assertEqual([x.issue for x in run({**INV, "amount": "20.00"}, ship=s)], ["RATE_MISMATCH"])

    def test_unknown_shipment(self):
        self.assertEqual([x.issue for x in run({**INV, "shipment_id": "S9"})], ["NO_SHIPMENT"])

    def test_wrong_forwarder(self):
        self.assertEqual([x.issue for x in run({**INV, "forwarder": "G"})], ["WRONG_FORWARDER"])

    def test_duplicate_second_line_only(self):
        f = run(extra=[{**INV, "invoice_id": "I2"}])
        self.assertEqual([(x.invoice_id, x.issue) for x in f], [("I2", "DUPLICATE")])

    def test_no_rate_outside_validity(self):
        self.assertEqual([x.issue for x in run(ship={**SHIP, "ship_date": "2027-01-05"})], ["NO_RATE"])

    def test_currency(self):
        self.assertEqual([x.issue for x in run({**INV, "currency": "USD"})], ["CURRENCY"])

    def test_surcharge_goes_to_a_person(self):
        f = run(extra=[{**INV, "invoice_id": "I2", "charge_type": "fuel surcharge", "amount": "14.00"}])
        self.assertEqual([x.issue for x in f], ["UNKNOWN_CHARGE"])


if __name__ == "__main__":
    unittest.main()
