import argparse
from pathlib import Path
from .check import load, check, write_report, summary

p = argparse.ArgumentParser(prog="invoice_check", description="Flag freight invoice lines that do not match the rate card.")
p.add_argument("folder", help="folder with rate_cards.csv, shipments.csv, invoices.csv")
p.add_argument("--out", default="exceptions.csv", help="exception list to write (default: exceptions.csv)")
a = p.parse_args()
cards, ships, invs = load(a.folder)
found = check(cards, ships, invs)
write_report(found, Path(a.out))
print(summary(found, len(invs)))
print(f"exception list: {a.out}")
