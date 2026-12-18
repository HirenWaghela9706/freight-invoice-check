# freight-invoice-check

Small tool that checks forwarder invoices against rate cards and shipments, and writes an exception list for the back office.

I built it as a worked example of the "match forwarder and 3PL invoices to rate cards and shipments; flag mismatches" kind of automation. **All data in `data/` is invented** (made by `make_sample_data.py`, fixed seed). It does not use any real company's rates, systems or documents.

## What it checks

For every invoice line:

| Code | Meaning |
|---|---|
| `NO_SHIPMENT` | shipment id not in the shipment list |
| `WRONG_FORWARDER` | shipment was booked with a different forwarder |
| `DUPLICATE` | same shipment and charge billed twice |
| `NO_RATE` | no rate card for that lane, mode and ship date |
| `CURRENCY` | invoice currency differs from the card |
| `UNKNOWN_CHARGE` | surcharge that is not on the card, goes to a person |
| `RATE_MISMATCH` | freight amount differs from `max(rate_per_kg x chargeable_kg, minimum charge)` by more than 1 % |

Lines that pass every check are not listed. Nothing is changed or paid automatically: the output is a list for a person to work through.

## Run it

```
python3 make_sample_data.py                      # optional, data/ is already there
python3 -m invoice_check data --out exceptions.csv
python3 -m unittest discover -s tests -t .
```

Python 3.9+, standard library only.

Result on the sample data (66 invoice lines, 17 flagged; the generator plants each error a known number of times and the checker finds all of them):

```
RATE_MISMATCH     4   ... +1560.13 vs card
CURRENCY          2
DUPLICATE         2
UNKNOWN_CHARGE    3
NO_SHIPMENT       1
WRONG_FORWARDER   1
NO_RATE           4   (one forwarder has no air rate card in the sample)
```

`sample_exceptions.csv` is that output.

## Browser page

```
python3 -m invoice_check.web
```

Open http://localhost:8000. Click "Run on sample data", or pick your own three CSV files. The page shows how many lines were flagged per issue (click a box to filter), the exception table, and a button to download the list as CSV. It runs only on your computer; files are not uploaded anywhere.

## Input files

- `rate_cards.csv`: forwarder, origin, destination, mode, unit, rate_per_kg, min_charge, currency, valid_from, valid_to
- `shipments.csv`: shipment_id, forwarder, origin, destination, mode, chargeable_kg, ship_date
- `invoices.csv`: invoice_id, forwarder, shipment_id, charge_type, amount, currency, invoice_date

## Simplified on purpose

- One rate per kg with a minimum charge. Real cards have weight breaks, per-pallet and per-container rates, fuel indexes and accessorials.
- `charge_type` is `freight` or a free-text surcharge; every surcharge is sent to a person.
- Invoices arrive as clean CSV. In practice the first step would be reading PDFs or portal exports, for example with an LLM extraction step whose output a person reviews before anything is posted.
- Tolerance (1 %) and the checks are plain code in `invoice_check/check.py`, easy to change per forwarder.

## Where it would go next

Run on a schedule against the forwarder portal export, post the exception list to Slack or Jira, and keep a log of what was approved so the same surcharge is not flagged again.
