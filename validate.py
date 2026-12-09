"""Checks run on every extracted invoice. Stdlib only, no model calls."""
import re
from datetime import date

TOLERANCE = 0.01  # one cent / penny / paisa
REQUIRED = ("vendor_name", "invoice_number", "invoice_date", "currency", "subtotal", "total")
NUMBERS = ("subtotal", "discount", "tax_amount", "total")

# Active ISO 4217 currency codes.
ISO_4217 = set("""
AED AFN ALL AMD ANG AOA ARS AUD AWG AZN BAM BBD BDT BGN BHD BIF BMD BND BOB BRL BSD BTN BWP BYN BZD
CAD CDF CHF CLP CNY COP CRC CUP CVE CZK DJF DKK DOP DZD EGP ERN ETB EUR FJD FKP GBP GEL GHS GIP GMD
GNF GTQ GYD HKD HNL HTG HUF IDR ILS INR IQD IRR ISK JMD JOD JPY KES KGS KHR KMF KPW KRW KWD KYD KZT
LAK LBP LKR LRD LSL LYD MAD MDL MGA MKD MMK MNT MOP MRU MUR MVR MWK MXN MYR MZN NAD NGN NIO NOK NPR
NZD OMR PAB PEN PGK PHP PKR PLN PYG QAR RON RSD RUB RWF SAR SBD SCR SDG SEK SGD SHP SLE SOS SRD SSP
STN SVC SYP SZL THB TJS TMT TND TOP TRY TTD TWD TZS UAH UGX USD UYU UZS VES VND VUV WST XAF XCD XCG
XOF XPF YER ZAR ZMW ZWG
""".split())


def _num(value):
    """The value as a float, or None if it is not a JSON number."""
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    return None


def _close(a, b, tolerance=TOLERANCE):
    return abs(a - b) <= tolerance + 1e-9


def validate(inv):
    """Return a list of plain-English problems. An empty list means the invoice passed every check."""
    issues = [f"missing {field}" for field in REQUIRED if inv.get(field) in (None, "")]

    dates = {}
    for field in ("invoice_date", "due_date"):
        value = inv.get(field)
        if value in (None, ""):
            continue
        try:
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
                raise ValueError
            dates[field] = date.fromisoformat(value)
        except (TypeError, ValueError):
            issues.append(f"{field} is not a valid YYYY-MM-DD date: {value!r}")
    if len(dates) == 2 and dates["due_date"] < dates["invoice_date"]:
        issues.append("due_date is before invoice_date")

    currency = inv.get("currency")
    if currency not in (None, "") and currency not in ISO_4217:
        issues.append(f"currency {currency!r} is not an ISO 4217 code")

    items = inv.get("line_items") or []
    if not items:
        issues.append("no line items")
    amounts = []
    for n, item in enumerate(items, 1):
        q, p, a = (_num(item.get(k)) for k in ("quantity", "unit_price", "amount"))
        if a is None:
            issues.append(f"line {n}: amount is not a number")
            continue
        amounts.append(a)
        # Unit prices are often printed rounded to the cent, so allow half a cent per unit.
        if q is not None and p is not None and not _close(q * p, a, max(TOLERANCE, abs(q) * 0.005)):
            issues.append(f"line {n}: {q:g} x {p:g} = {q * p:.2f}, but the amount is {a:.2f}")

    # Missing discount or tax counts as zero; anything else that isn't a number is a problem.
    values = {}
    for field in NUMBERS:
        raw = inv.get(field)
        if raw is None:
            values[field] = 0.0 if field in ("discount", "tax_amount") else None
        elif _num(raw) is None:
            issues.append(f"{field} is not a number: {raw!r}")
            values[field] = None
        else:
            values[field] = _num(raw)
    subtotal, discount, tax, total = (values[f] for f in NUMBERS)

    if subtotal is not None and items and len(amounts) == len(items) and not _close(sum(amounts), subtotal):
        issues.append(f"line items add up to {sum(amounts):.2f}, but the subtotal is {subtotal:.2f}")
    if None not in (subtotal, discount, tax, total) and not _close(subtotal - discount + tax, total):
        issues.append(f"subtotal - discount + tax = {subtotal - discount + tax:.2f}, but the total is {total:.2f}")
    return issues
