from fastapi import FastAPI
from pydantic import BaseModel
from fastapi.middleware.cors import CORSMiddleware

import re
from dateutil.parser import parse

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

class Invoice(BaseModel):
    invoice_text: str


def money(text):
    if text is None:
        return None

    text = text.replace(",", "")
    nums = re.findall(r"\d+(?:\.\d+)?", text)

    if nums:
        return float(nums[0])

    return None


@app.post("/extract")
def extract(data: Invoice):

    txt = data.invoice_text

    invoice_no = None
    vendor = None
    date = None
    amount = None
    tax = None
    currency = None

    # invoice number
    patterns = [
        r"Invoice\s*(?:No|#|Number)?\s*[:\-]?\s*([A-Za-z0-9\/\-]+)",
        r"Ref\s*[:\-]?\s*([A-Za-z0-9\/\-]+)"
    ]

    for p in patterns:
        m = re.search(p, txt, re.I)
        if m:
            invoice_no = m.group(1)
            break

    # vendor
    vendor_patterns = [
        r"Vendor\s*[:\-]\s*(.+)",
        r"Supplier\s*[:\-]\s*(.+)"
    ]

    for p in vendor_patterns:
        m = re.search(p, txt, re.I)
        if m:
            vendor = m.group(1).strip()
            break

    # date

    date_patterns = [
        r"Date\s*[:\-]\s*(.+)",
        r"Issued\s*[:\-]\s*(.+)"
    ]

    for p in date_patterns:
        m = re.search(p, txt, re.I)
        if m:
            try:
                date = parse(m.group(1)).date().isoformat()
            except:
                pass
            break

    # subtotal

    m = re.search(r"Subtotal.*?([\d,]+\.\d+)", txt, re.I)

    if m:
        amount = money(m.group(1))

    # tax

    m = re.search(r"(GST|IGST|CGST|SGST|VAT).*?([\d,]+\.\d+)", txt, re.I)

    if m:
        tax = money(m.group(2))

    # currency

    m = re.search(r"Currency\s*[:\-]\s*([A-Z]{3})", txt)

    if m:
        currency = m.group(1)

    if currency is None:

        if "Rs" in txt or "₹" in txt:
            currency = "INR"

        elif "$" in txt:
            currency = "USD"

        elif "€" in txt:
            currency = "EUR"

    return {
        "invoice_no": invoice_no,
        "date": date,
        "vendor": vendor,
        "amount": amount,
        "tax": tax,
        "currency": currency
    }