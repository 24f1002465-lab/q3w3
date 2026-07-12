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


def parse_money(text):

    if text is None:
        return None

    nums = re.findall(r"\d[\d,]*(?:\.\d+)?", text)

    if not nums:
        return None

    return float(nums[-1].replace(",", ""))


def parse_date(text):

    if not text:
        return None

    text = text.strip()

    try:

        # Already ISO
        if re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
            return text

        # dd/mm/yyyy or mm/dd/yyyy
        if re.fullmatch(r"\d{1,2}/\d{1,2}/\d{4}", text):

            d, m, y = map(int, text.split("/"))

            if d > 12:
                return parse(text, dayfirst=True).date().isoformat()

            elif m > 12:
                return parse(text, dayfirst=False).date().isoformat()

            else:
                return parse(text, dayfirst=True).date().isoformat()

        return parse(text, dayfirst=True).date().isoformat()

    except:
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

    # ---------------- Invoice Number ----------------

    invoice_patterns = [
        r"(?:Invoice|Bill)\s*(?:No|Number|#|ID)?\s*[:\-]?\s*([A-Za-z0-9\-/]+)",
        r"Invoice\s*No\.\s*([A-Za-z0-9\-/]+)",
        r"Invoice\s*#\s*([A-Za-z0-9\-/]+)",
        r"Reference\s*[:\-]?\s*([A-Za-z0-9\-/]+)",
        r"Ref\s*[:\-]?\s*([A-Za-z0-9\-/]+)",
        r"Order\s*No\s*[:\-]?\s*([A-Za-z0-9\-/]+)"
    ]

    for pattern in invoice_patterns:

        m = re.search(pattern, txt, re.I)

        if m:
            invoice_no = m.group(1).strip()
            break

    # ---------------- Vendor ----------------

    vendor_patterns = [
        r"Vendor\s*[:\-]\s*(.+)",
        r"Supplier\s*[:\-]\s*(.+)",
        r"Seller\s*[:\-]\s*(.+)",
        r"Company\s*[:\-]\s*(.+)",
        r"Billed\s*By\s*[:\-]\s*(.+)",
        r"From\s*[:\-]\s*(.+)"
    ]

    for pattern in vendor_patterns:

        m = re.search(pattern, txt, re.I)

        if m:
            vendor = m.group(1).strip()
            break

    if vendor is None:

        first = txt.splitlines()[0].strip()

        if len(first) < 60 and "invoice" not in first.lower():
            vendor = first

    # ---------------- Date ----------------

    date_patterns = [
        r"Invoice\s*Date\s*[:\-]\s*(.+)",
        r"Bill\s*Date\s*[:\-]\s*(.+)",
        r"Issue(?:d)?\s*[:\-]\s*(.+)",
        r"Dated\s*[:\-]?\s*(.+)",
        r"Date\s*[:\-]\s*(.+)"
    ]

    for pattern in date_patterns:

        m = re.search(pattern, txt, re.I)

        if m:
            date = parse_date(m.group(1))
            break

    # ---------------- Amount ----------------

    for line in txt.splitlines():

        if re.search(
            r"(Subtotal|Sub\s*Total|Net\s*Amount|Taxable\s*Amount|Amount\s*Before\s*Tax)",
            line,
            re.I,
        ):

            amount = parse_money(line)

            if amount is not None:
                break
        # ---------------- Tax ----------------

    for line in txt.splitlines():

        if re.search(
            r"\b(GST|IGST|CGST|SGST|VAT|Tax)\b",
            line,
            re.I,
        ):

            numbers = re.findall(r"\d[\d,]*(?:\.\d+)?", line)

            if numbers:

                values = []

                for n in numbers:

                    val = float(n.replace(",", ""))

                    # Ignore tax percentages like 5, 12, 18, 28
                    if val in (5, 12, 18, 28):
                        continue

                    values.append(val)

                if values:
                    tax = values[-1]
                    break

    # ---------------- Currency ----------------

    m = re.search(
        r"Currency\s*[:\-]?\s*([A-Z]{3})",
        txt,
        re.I,
    )

    if m:

        currency = m.group(1).upper()

    else:

        upper = txt.upper()

        if "INR" in upper or "₹" in txt or "RS." in upper or "RS " in upper:
            currency = "INR"

        elif "USD" in upper or "$" in txt:
            currency = "USD"

        elif "EUR" in upper or "€" in txt:
            currency = "EUR"

        elif "GBP" in upper or "£" in txt:
            currency = "GBP"

        elif "AUD" in upper:
            currency = "AUD"

        elif "CAD" in upper:
            currency = "CAD"

    # ---------------- Fallbacks ----------------

    if amount is None:

        for line in txt.splitlines():

            if re.search(r"subtotal|sub total", line, re.I):

                amount = parse_money(line)

                if amount is not None:
                    break

    if tax is None:

        for line in txt.splitlines():

            if re.search(r"gst|igst|cgst|sgst|vat|tax", line, re.I):

                amount_list = re.findall(r"\d[\d,]*(?:\.\d+)?", line)

                if len(amount_list) >= 2:

                    tax = float(amount_list[-1].replace(",", ""))

                    break

    return {
        "invoice_no": invoice_no,
        "date": date,
        "vendor": vendor,
        "amount": amount,
        "tax": tax,
        "currency": currency,
    }
