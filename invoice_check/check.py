"""Match freight invoice lines to shipments and rate cards, and flag what does not match.

Inputs are three CSV files (see README). Output is a list of Finding rows, one per problem.
Standard library only, so it runs anywhere Python 3.9+ runs.
"""
import csv
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

TOLERANCE = Decimal("0.01")  # 1 % difference is accepted as rounding
FREIGHT = "freight"


@dataclass
class Finding:
    invoice_id: str
    line: int
    shipment_id: str
    issue: str          # short code, see ISSUES
    detail: str
    invoiced: Decimal
    expected: Decimal   # 0 when there is nothing to compare against

    @property
    def difference(self):
        return self.invoiced - self.expected


ISSUES = {
    "NO_SHIPMENT": "invoice line refers to a shipment we have no record of",
    "WRONG_FORWARDER": "shipment was booked with a different forwarder",
    "DUPLICATE": "same shipment and charge billed twice",
    "NO_RATE": "no rate card covers this lane, mode and date",
    "RATE_MISMATCH": "freight charge differs from rate card (rate x chargeable kg, minimum applied)",
    "CURRENCY": "invoice currency differs from rate card currency",
    "UNKNOWN_CHARGE": "surcharge not on the rate card, needs a person to approve",
}


def read(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def d(s):
    return date.fromisoformat(s)


def money(x):
    return Decimal(x).quantize(Decimal("0.01"), ROUND_HALF_UP)


def load(folder):
    folder = Path(folder)
    return read(folder / "rate_cards.csv"), read(folder / "shipments.csv"), read(folder / "invoices.csv")


def find_rate(cards, forwarder, origin, dest, mode, on):
    hits = [c for c in cards
            if (c["forwarder"], c["origin"], c["destination"], c["mode"]) == (forwarder, origin, dest, mode)
            and d(c["valid_from"]) <= on <= d(c["valid_to"])]
    return hits[0] if hits else None


def check(cards, shipments, invoices):
    ship = {s["shipment_id"]: s for s in shipments}
    seen, out = set(), []
    for n, inv in enumerate(invoices, start=2):  # line 1 is the header
        base = dict(invoice_id=inv["invoice_id"], line=n, shipment_id=inv["shipment_id"])
        amount = money(inv["amount"])
        s = ship.get(inv["shipment_id"])
        if s is None:
            out.append(Finding(**base, issue="NO_SHIPMENT", detail="shipment id not in shipments.csv",
                               invoiced=amount, expected=Decimal(0)))
            continue
        if s["forwarder"] != inv["forwarder"]:
            out.append(Finding(**base, issue="WRONG_FORWARDER",
                               detail=f"booked with {s['forwarder']}, billed by {inv['forwarder']}",
                               invoiced=amount, expected=Decimal(0)))
            continue
        key = (inv["shipment_id"], inv["charge_type"])
        if key in seen:
            out.append(Finding(**base, issue="DUPLICATE", detail=f"{inv['charge_type']} already billed for this shipment",
                               invoiced=amount, expected=Decimal(0)))
            continue
        seen.add(key)
        card = find_rate(cards, s["forwarder"], s["origin"], s["destination"], s["mode"], d(s["ship_date"]))
        if card is None:
            out.append(Finding(**base, issue="NO_RATE",
                               detail=f"{s['origin']}-{s['destination']} {s['mode']} on {s['ship_date']}",
                               invoiced=amount, expected=Decimal(0)))
            continue
        if inv["currency"] != card["currency"]:
            out.append(Finding(**base, issue="CURRENCY", detail=f"billed {inv['currency']}, card {card['currency']}",
                               invoiced=amount, expected=Decimal(0)))
            continue
        if inv["charge_type"] != FREIGHT:
            out.append(Finding(**base, issue="UNKNOWN_CHARGE", detail=inv["charge_type"],
                               invoiced=amount, expected=Decimal(0)))
            continue
        expected = money(max(Decimal(card["rate_per_kg"]) * Decimal(s["chargeable_kg"]), Decimal(card["min_charge"])))
        if abs(amount - expected) > expected * TOLERANCE:
            out.append(Finding(**base, issue="RATE_MISMATCH",
                               detail=f"{s['chargeable_kg']} kg x {card['rate_per_kg']} (min {card['min_charge']})",
                               invoiced=amount, expected=expected))
    return out


def write_report(findings, path):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["invoice_id", "line", "shipment_id", "issue", "detail", "invoiced", "expected", "difference"])
        for x in findings:
            w.writerow([x.invoice_id, x.line, x.shipment_id, x.issue, x.detail, x.invoiced, x.expected,
                        x.difference if x.expected else ""])


def summary(findings, total_lines):
    lines = [f"{total_lines} invoice lines checked, {len(findings)} flagged"]
    for code, text in ISSUES.items():
        rows = [x for x in findings if x.issue == code]
        if rows:
            over = sum((x.difference for x in rows if x.expected), Decimal(0))
            extra = f", {over:+.2f} vs card" if code == "RATE_MISMATCH" else ""
            lines.append(f"  {code:<15} {len(rows):>3}  {text}{extra}")
    return "\n".join(lines)
