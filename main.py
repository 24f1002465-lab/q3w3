from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

import re
from dateutil.parser import parse

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class InvoiceRequest(BaseModel):
    invoice_text: str


def parse_money(value):
    if not value:
        return None

    value = value.replace(",", "")
    m = re.search(r"(\d+(?:\.\d+)?)", value)

    if m:
        return float(m.group(1))

    return None


def parse_date(text):
    if not text:
        return None

    text = text.strip()

    try:
        # Already ISO
        if re.match(r"^\d{4}-\d{2}-\d{2}$", text):
            return text

        return parse(text, dayfirst=True).date().isoformat()

    except Exception:
        return None


@app.get("/")
def home():
    return {"status": "running"}


@app.post("/extract")
def extract(req: InvoiceRequest):

    txt = req.invoice_text

    invoice_no = None
    vendor = None
    date = None
    amount = None
    tax = None
    currency = None

    # -----------------------------
    # Invoice Number
    # -----------------------------

    invoice_patterns = [
        r"Invoice\s*(?:No|Number|#|ID)?\s*[:\-]?\s*([A-Za-z0-9\-\/]+)",
        r"Ref(?:erence)?\s*[:\-]?\s*([A-Za-z0-9\-\/]+)",
        r"Invoice\s*ID\s*[:\-]?\s*([A-Za-z0-9\-\/]+)"
    ]

    for p in invoice_patterns:
        m = re.search(p, txt, re.I)

        if m:
            invoice_no = m.group(1).strip()
            break

    # -----------------------------
    # Vendor
    # -----------------------------

    vendor_patterns = [
        r"Vendor\s*[:\-]\s*(.+)",
        r"Supplier\s*[:\-]\s*(.+)",
        r"Seller\s*[:\-]\s*(.+)",
        r"From\s*[:\-]\s*(.+)"
    ]

    for p in vendor_patterns:
        m = re.search(p, txt, re.I)

        if m:
            vendor = m.group(1).strip()
            break

    # -----------------------------
    # Date
    # -----------------------------

    date_patterns = [
        r"Invoice\s*Date\s*[:\-]\s*(.+)",
        r"Bill\s*Date\s*[:\-]\s*(.+)",
        r"Issue(?:d)?\s*[:\-]\s*(.+)",
        r"Date\s*[:\-]\s*(.+)",
        r"Dated\s*[:\-]?\s*(.+)"
    ]

    for p in date_patterns:
        m = re.search(p, txt, re.I)

        if m:
            date = parse_date(m.group(1))
            break

    # -----------------------------
    # Amount (Subtotal)
    # -----------------------------

    # -----------------------------
# Amount (Subtotal)
# -----------------------------

amount = None

for line in txt.splitlines():

    if re.search(
        r"(Subtotal|Sub\s*Total|Amount\s*Before\s*Tax|Taxable\s*Amount|Net\s*Amount)",
        line,
        re.I,
    ):

        numbers = re.findall(r"\d[\d,]*(?:\.\d+)?", line)

        if numbers:

            amount = float(numbers[-1].replace(",", ""))

            break

    # -----------------------------
    # Tax
    # -----------------------------

    # -----------------------------
# Tax
# -----------------------------

tax = None

for line in txt.splitlines():

    if re.search(r"\b(GST|IGST|CGST|SGST|VAT|Tax)\b", line, re.I):

        numbers = re.findall(r"\d[\d,]*(?:\.\d+)?", line)

        if numbers:

            # Remove percentages like 18 or 8 if present
            values = []

            for n in numbers:
                val = float(n.replace(",", ""))
                values.append(val)

            # Tax amount is almost always the largest value on the tax line
            tax = max(values)

            break

    # -----------------------------
    # Currency
    # -----------------------------

    m = re.search(r"Currency\s*[:\-]\s*([A-Z]{3})", txt)

    if m:
        currency = m.group(1)

    else:

        if "₹" in txt or "Rs." in txt or "Rs " in txt or "INR" in txt:
            currency = "INR"

        elif "$" in txt or "USD" in txt:
            currency = "USD"

        elif "EUR" in txt or "€" in txt:
            currency = "EUR"

        elif "GBP" in txt or "£" in txt:
            currency = "GBP"

        return {
            "invoice_no": invoice_no,
            "date": date,
            "vendor": vendor,
            "amount": amount,
            "tax": tax,
            "currency": currency,
    }
