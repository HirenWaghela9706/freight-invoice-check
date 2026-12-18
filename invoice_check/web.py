"""Tiny local web page for the checker: python3 -m invoice_check.web  ->  http://localhost:8000
Standard library only. The page reads the three CSV files in the browser and sends their text to /check."""
import csv, io, json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from .check import check, load, ISSUES

DATA = Path(__file__).resolve().parent.parent / "data"
PAGE = (Path(__file__).parent / "page.html").read_text(encoding="utf-8")


def rows(text):
    return list(csv.DictReader(io.StringIO(text)))


def run(cards, ships, invs):
    found = check(cards, ships, invs)
    return {"lines": len(invs), "issues": ISSUES, "findings": [
        dict(invoice_id=f.invoice_id, line=f.line, shipment_id=f.shipment_id, issue=f.issue, detail=f.detail,
             invoiced=str(f.invoiced), expected=str(f.expected) if f.expected else "",
             difference=str(f.difference) if f.expected else "") for f in found]}


class Handler(BaseHTTPRequestHandler):
    def send(self, code, body, kind):
        data = body.encode("utf-8")
        self.send_response(code); self.send_header("Content-Type", kind); self.send_header("Content-Length", str(len(data))); self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path == "/sample":
            self.send(200, json.dumps(run(*load(DATA))), "application/json")
        else:
            self.send(200, PAGE, "text/html; charset=utf-8")

    def do_POST(self):
        try:
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            out = run(rows(body["rate_cards"]), rows(body["shipments"]), rows(body["invoices"]))
            self.send(200, json.dumps(out), "application/json")
        except (KeyError, ValueError, TypeError) as e:  # missing column, bad number or date, not JSON
            self.send(400, json.dumps({"error": f"Could not read the files: {e!r}. Check the column names against the README."}), "application/json")

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    print("Open http://localhost:8000  (Ctrl+C to stop)")
    HTTPServer(("127.0.0.1", 8000), Handler).serve_forever()
