"""Write invented sample data into data/. Fixed seed, so the output is the same every run.
Every error type the checker knows about is planted a known number of times (see EXPECTED at the bottom)."""
import csv, random
from datetime import date, timedelta
from pathlib import Path

random.seed(7)
out = Path(__file__).parent / "data"
out.mkdir(exist_ok=True)

FWD = ["Nordfracht", "Baltic Cargo", "Rheinlogistik"]
LANES = [("Hamburg", "Amsterdam", "road"), ("Hamburg", "Gdansk", "road"), ("Rotterdam", "Berlin", "road"),
         ("Shanghai", "Hamburg", "sea"), ("Frankfurt", "Amsterdam", "air")]
RATE = {"road": (0.18, 90), "sea": (0.09, 250), "air": (2.40, 180)}

cards = []
for f in FWD:
    for o, dst, m in LANES:
        base, minimum = RATE[m]
        cards.append(dict(forwarder=f, origin=o, destination=dst, mode=m, unit="kg",
                          rate_per_kg=round(base * random.uniform(0.9, 1.15), 3), min_charge=minimum, currency="EUR",
                          valid_from="2026-01-01", valid_to="2026-12-31"))
# Rheinlogistik has no Frankfurt-Amsterdam air card in the sample, so those shipments find no rate
cards = [c for c in cards if not (c["forwarder"] == "Rheinlogistik" and c["mode"] == "air")]

ships = []
for i in range(1, 61):
    f = random.choice(FWD)
    o, dst, m = random.choice(LANES)
    ships.append(dict(shipment_id=f"SH-{1000+i}", forwarder=f, origin=o, destination=dst, mode=m,
                      chargeable_kg=random.randint(40, 4200), ship_date=(date(2026, 10, 1) + timedelta(days=random.randint(0, 60))).isoformat()))

def card_for(s):
    return next((c for c in cards if (c["forwarder"], c["origin"], c["destination"], c["mode"]) ==
                 (s["forwarder"], s["origin"], s["destination"], s["mode"])), None)

invs = []
for n, s in enumerate(ships, 1):
    c = card_for(s)
    amt = round(max(c["rate_per_kg"] * s["chargeable_kg"], c["min_charge"]), 2) if c else round(s["chargeable_kg"] * 0.2, 2)
    invs.append(dict(invoice_id=f"INV-{s['forwarder'][:3].upper()}-{200+n}", forwarder=s["forwarder"], shipment_id=s["shipment_id"],
                     charge_type="freight", amount=amt, currency="EUR", invoice_date=(date.fromisoformat(s["ship_date"]) + timedelta(days=14)).isoformat()))

def ok_rows():  # lines that have a card and are still clean
    return [i for i in invs if card_for(next(s for s in ships if s["shipment_id"] == i["shipment_id"]))]

clean = ok_rows()
# plant errors
for i in random.sample(clean, 4):           # rate mismatch: billed 8-20 % too high
    i["amount"] = round(i["amount"] * random.uniform(1.08, 1.2), 2)
    i["_planted"] = "RATE_MISMATCH"
rest = [i for i in clean if "_planted" not in i]
for i in random.sample(rest, 2):            # wrong currency
    i["currency"] = "USD"; i["_planted"] = "CURRENCY"
rest = [i for i in clean if "_planted" not in i]
dups = random.sample(rest, 2)               # duplicate billing
for i in dups:
    invs.append({**i, "invoice_id": i["invoice_id"] + "-B"})
for i in random.sample([i for i in rest if i not in dups], 3):   # surcharge not on card
    invs.append({**i, "invoice_id": i["invoice_id"] + "-S", "charge_type": random.choice(["fuel surcharge", "peak season", "handling"]), "amount": round(i["amount"] * 0.07, 2)})
invs.append(dict(invoice_id="INV-NOR-999", forwarder="Nordfracht", shipment_id="SH-9999", charge_type="freight", amount=412.50, currency="EUR", invoice_date="2026-12-01"))
wrong = next(i for i in invs if i["forwarder"] == "Baltic Cargo" and "_planted" not in i and i in clean)
wrong["forwarder"] = "Nordfracht"

for i in invs: i.pop("_planted", None)
def dump(name, rows):
    with open(out / name, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
dump("rate_cards.csv", cards); dump("shipments.csv", ships); dump("invoices.csv", invs)
print(f"wrote {len(cards)} rate cards, {len(ships)} shipments, {len(invs)} invoice lines to {out}")
