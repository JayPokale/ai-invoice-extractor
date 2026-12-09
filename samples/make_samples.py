#!/usr/bin/env python3
"""Generate the 8 sample invoices (text PDFs) and their ground truth, expected.json.

Every company, address, tax number and bank detail here is made up.
Run from the project folder:  .venv/bin/python samples/make_samples.py
"""
import json
from datetime import date, datetime, timezone
from decimal import ROUND_HALF_UP, Decimal as D
from pathlib import Path

from fpdf import FPDF, FontFace

HERE = Path(__file__).parent


def r2(x):
    return D(x).quantize(D("0.01"), ROUND_HALF_UP)


def money(x, style):
    """1,234.56 (en) | 1.234,56 (de) | 1,23,456.00 (in, Indian grouping)."""
    s = f"{r2(x):,.2f}"
    if style == "de":
        return s.translate(str.maketrans(",.", ".,"))
    if style == "in":
        whole, frac = f"{r2(x):.2f}".split(".")
        head, groups = whole[:-3], [whole[-3:]]
        while head:
            groups.insert(0, head[-2:])
            head = head[:-2]
        return ",".join(groups) + "." + frac
    return s


def qty(q, style):
    s = format(q, "f")
    return s.replace(".", ",") if style == "de" else s


# ---------------------------------------------------------------- invoices --

INVOICES = [
    dict(
        file="01_uk_vat.pdf", layout="classic", title="INVOICE",
        vendor="Harbour Lane Print Co. Ltd",
        address=["Unit 4, Quayside Works", "Bristol BS1 0AA", "United Kingdom"],
        tax_label="VAT Reg. No.", tax_id="GB 123 4567 89",
        number="HLP-2026-0142", date=date(2026, 3, 14), due=date(2026, 4, 13), date_fmt="%d %B %Y",
        currency="GBP", sym="£", num="en",
        bill_to=["Accounts Team", "Fenwick & Rowe Interiors Ltd", "22 Market Street", "Bath BA1 0ZZ"],
        items=[
            ("A5 flyers, 350gsm silk, double-sided", "2000", "0.085"),
            ("Business cards, 400gsm matt", "500", "0.12"),
            ("Roller banner 850 x 2000 mm", "2", "64.50"),
            ("Design and artwork setup (hours)", "3", "45.00"),
        ],
        tax_rate="20", labels=("Subtotal", "VAT @ 20%", "Total due"),
        notes=["Payment by bank transfer within 30 days.", "Sort code 00-00-00  Account 00000000  Reference HLP-2026-0142"],
    ),
    dict(
        file="02_us_sales_tax.pdf", layout="band", color=(28, 69, 135),
        vendor="Lone Mesa Office Supply LLC",
        address=["1180 Ridgeway Blvd, Suite 200", "Austin, TX 78701", "(512) 555-0142"],
        number="LM-58213", date=date(2026, 3, 9), due=date(2026, 4, 8), date_fmt="%m/%d/%Y",
        currency="USD", sym="$", num="en",
        bill_to=["Accounts Payable", "Cedar Point Dental Group", "4410 Lamar Ave", "Austin, TX 78756"],
        items=[
            ("Copy paper, letter, 10-ream case", "6", "54.99"),
            ("Black toner cartridge, high yield", "4", "89.50"),
            ("Ergonomic mesh office chair", "2", "249.00"),
            ("Desk organizer set, bamboo", "5", "18.75"),
            ("Delivery and setup", "1", "45.00"),
        ],
        tax_rate="8.25", labels=("Subtotal", "Sales Tax (8.25%)", "Total Due (USD)"),
        notes=["Terms: Net 30. Make checks payable to Lone Mesa Office Supply LLC.", "Thank you for your business!"],
    ),
    dict(
        file="03_de_mwst.pdf", layout="german",
        vendor="Nordlicht Werkstatt GmbH", address=["Hafenstraße 12", "20457 Hamburg"],
        tax_label="USt-IdNr.", tax_id="DE123456789",
        number="RE-2026-0317", date=date(2026, 2, 3), due=date(2026, 2, 17), date_fmt="%d.%m.%Y",
        currency="EUR", sym="€", num="de", customer_no="K-20418",
        bill_to=["Elbufer Design AG", "Buchhaltung", "Am Kaiserkai 7", "20457 Hamburg"],
        items=[
            ("Montage Regalsystem Lager", "2.5", "68.00", "Std."),
            ("Stahlregal 2000 x 1000 mm", "4", "289.90", "Stk."),
            ("Fachboden verzinkt", "12", "24.50", "Stk."),
            ("Anfahrtspauschale", "1", "35.00", "Pausch."),
        ],
        tax_rate="19", labels=("Zwischensumme (netto)", "zzgl. 19 % MwSt.", "Gesamtbetrag"),
    ),
    dict(
        file="04_in_gst.pdf", layout="gst",
        vendor="Sahyadri Office Systems Pvt. Ltd.",
        address=["Plot 18, MIDC Industrial Area", "Bhiwandi, Maharashtra 421302"],
        tax_label="GSTIN", tax_id="27ABCDE1234F1Z5",
        number="SOS/2025-26/0891", date=date(2026, 1, 5), due=date(2026, 2, 4), date_fmt="%d-%b-%Y",
        currency="INR", sym="Rs. ", num="in",
        bill_to=["Accounts Team", "Konkan Home Furnishings", "14 FC Road, Shivajinagar", "Pune, Maharashtra 411005",
                 "GSTIN: 27PQRST5678K1Z2"],
        items=[
            ("Modular workstation, 2-seater", "4", "18500.00", "9403"),
            ("Mid-back office chair", "8", "6250.00", "9401"),
            ("Steel storage cabinet, 4-shelf", "2", "12800.00", "9403"),
            ("Installation charges", "1", "3500.00", "9954"),
        ],
        tax_rate="18", split_tax=True,
        words="Rupees One Lakh Eighty Thousand Six Hundred Fifty Eight Only",
    ),
    dict(
        file="05_au_multipage.pdf", layout="classic", title="TAX INVOICE", page_numbers=True,
        vendor="Cobalt Ridge Electrical Wholesale Pty Ltd",
        address=["45 Foundry Road", "Geelong VIC 3220", "Australia"],
        tax_label="ABN", tax_id="12 345 678 901",
        number="CR-104877", date=date(2026, 2, 12), due=date(2026, 3, 14), date_fmt="%d/%m/%Y",
        currency="AUD", sym="$", num="en",
        bill_to=["Accounts Team", "Southbank Fitout Services Pty Ltd", "9 Wharf Street", "Southbank VIC 3006"],
        items=[
            ("Twin & earth cable 2.5mm, 100 m roll", "6", "189.00"),
            ("Twin & earth cable 1.5mm, 100 m roll", "4", "139.00"),
            ("Building wire 6mm, 100 m roll", "2", "248.50"),
            ("Rigid conduit 20mm, 4 m length", "40", "6.40"),
            ("Rigid conduit 25mm, 4 m length", "25", "8.90"),
            ("Flexible conduit 20mm, 25 m coil", "3", "32.75"),
            ("Conduit saddles 20mm, pack of 50", "6", "11.20"),
            ("Double power point, white", "48", "12.75"),
            ("Single power point, white", "20", "9.80"),
            ("Weatherproof double power point", "6", "38.60"),
            ("USB-C double power point", "12", "44.90"),
            ("Light switch, 1 gang", "30", "7.15"),
            ("Light switch, 2 gang", "18", "9.60"),
            ("Light switch, 3 gang", "6", "12.40"),
            ("Dimmer switch, LED compatible", "8", "39.95"),
            ("LED downlight 10W, warm white", "60", "18.50"),
            ("LED downlight 13W, cool white", "24", "21.20"),
            ("LED batten 1200mm, 40W", "16", "54.30"),
            ("LED panel 600 x 600mm", "10", "86.00"),
            ("Exit sign, LED maintained", "4", "118.00"),
            ("Emergency light, recessed", "8", "92.40"),
            ("Smoke alarm 240V, interconnectable", "9", "46.80"),
            ("Exhaust fan 250mm, ducted", "5", "72.40"),
            ("Ceiling fan 1300mm, white", "3", "189.00"),
            ("RCD safety switch 40A", "6", "64.00"),
            ("Circuit breaker 16A, 1 pole", "14", "14.30"),
            ("Circuit breaker 20A, 1 pole", "10", "14.30"),
            ("Circuit breaker 32A, 3 pole", "2", "58.90"),
            ("Main switch 63A, 3 pole", "1", "46.20"),
            ("Distribution board, 36 pole", "1", "312.00"),
            ("Junction box, IP66", "15", "11.45"),
            ("Cable ties 300mm, pack of 100", "10", "8.20"),
            ("Insulation tape, assorted 10 pack", "5", "9.95"),
            ("Wall plate, blank", "12", "3.90"),
            ("Data outlet, Cat6, single", "20", "14.60"),
            ("Cat6 cable, 305 m box", "2", "265.00"),
            ("Patch lead Cat6, 2 m", "20", "4.75"),
            ("Earth stake, 1.2 m copper", "2", "27.80"),
            ("Cable lugs 16mm, pack of 10", "3", "13.40"),
            ("Delivery to site, Geelong metro", "1", "65.00"),
        ],
        tax_rate="10", labels=("Subtotal (ex GST)", "GST 10%", "Total (inc GST)"),
        notes=["All amounts in Australian dollars. Payment due within 30 days.",
               "EFT: BSB 000-000  Account 00000000  Reference CR-104877"],
    ),
    dict(
        file="06_ca_discount.pdf", layout="band", color=(120, 63, 32),
        vendor="Maple Hollow Coffee Roasters Inc.",
        address=["310 Riverbend Ave", "Calgary, AB T2P 0Z0", "GST/HST No. 123456789 RT0001"],
        tax_id="123456789 RT0001",
        number="MH-2026-077", date=date(2026, 2, 20), due=date(2026, 3, 22), date_fmt="%Y-%m-%d",
        currency="CAD", sym="$", num="en",
        bill_to=["Accounts Team", "Bowline Cafe Ltd", "88 Kensington Rd NW", "Calgary, AB T2N 0Z0"],
        items=[
            ("House blend whole bean, 5 lb bag", "12", "62.00"),
            ("Single origin Ethiopia, 5 lb bag", "6", "78.50"),
            ("Decaf Colombia, 2 lb bag", "8", "31.25"),
            ("Paper cups 12 oz, case of 1000", "3", "95.00"),
            ("Espresso machine descaling kit", "2", "24.99"),
        ],
        discount_pct="10", tax_rate="5",
        labels=("Subtotal", "GST 5%", "Total (CAD)"), discount_label="Wholesale discount (10%)",
        notes=["Payment due within 30 days by e-transfer.", "Thank you for your business!"],
    ),
    dict(
        # Deliberate error: the printed subtotal is 60.00 more than the line items add up to.
        file="07_uk_arithmetic_error.pdf", layout="classic", title="INVOICE", subtotal_error="60.00",
        vendor="Thistle & Pine Cleaning Services Ltd",
        address=["3 Bonnington Mews", "Edinburgh EH6 0ZZ", "United Kingdom"],
        tax_label="VAT No.", tax_id="GB 987 6543 21",
        number="INV-3381", date=date(2026, 2, 28), due=date(2026, 3, 14), date_fmt="%d/%m/%Y",
        currency="GBP", sym="£", num="en",
        bill_to=["Accounts Team", "Leith Harbour Architects LLP", "40 Shore Place", "Edinburgh EH6 0YY"],
        items=[
            ("Office cleaning, February (20 visits)", "20", "42.00"),
            ("Window cleaning, external", "1", "180.00"),
            ("Carpet deep clean, meeting rooms", "2", "95.00"),
            ("Consumables and supplies", "1", "30.00"),
        ],
        tax_rate="20", labels=("Subtotal", "VAT 20%", "Total"),
        notes=["Please pay within 14 days quoting the invoice number."],
    ),
    dict(
        # Deliberately missing: no invoice date and no due date anywhere on the page.
        file="08_nz_missing_date.pdf", layout="simple",
        vendor="Orchard Byte Web Services Ltd",
        address=["Level 2, 14 Harbour Quay", "Wellington 6011", "New Zealand"],
        tax_label="GST No.", tax_id="123-456-789",
        number="OB-0219", date=None, due=None,
        currency="NZD", sym="$", num="en",
        bill_to=["Accounts Team", "Kowhai Lane Physiotherapy Ltd", "5 Kowhai Lane", "Lower Hutt 5010"],
        items=[
            ("Website hosting, 12 months", "1", "360.00"),
            ("SSL certificate renewal", "1", "89.00"),
            ("Content updates (hours)", "4.5", "85.00"),
        ],
        tax_rate="15", labels=("Subtotal", "GST 15%", "Total NZD"),
        notes=["Payment terms: 14 days.", "Bank account 00-0000-0000000-00, reference OB-0219."],
    ),
]


def compute(inv):
    """Fill in line amounts and totals with Decimal arithmetic, as printed on the invoice."""
    inv["lines"] = [(d, D(q), D(p), r2(D(q) * D(p)), *rest) for d, q, p, *rest in inv["items"]]
    inv["subtotal"] = sum(line[3] for line in inv["lines"]) + D(inv.get("subtotal_error", "0"))
    inv["discount"] = r2(inv["subtotal"] * D(inv.get("discount_pct", "0")) / 100)
    net = inv["subtotal"] - inv["discount"]
    if inv.get("split_tax"):  # Indian intra-state GST: CGST + SGST, each half the rate
        inv["half_tax"] = r2(net * D(inv["tax_rate"]) / 200)
        inv["tax"] = inv["half_tax"] * 2
    else:
        inv["tax"] = r2(net * D(inv["tax_rate"]) / 100)
    inv["total"] = net + inv["tax"]


def fmt_date(inv, d):
    return d.strftime(inv["date_fmt"]) if d else None


def m(inv, x):
    return inv["sym"] + money(x, inv["num"])


# ----------------------------------------------------------------- drawing --

class Doc(FPDF):
    def __init__(self, inv, **kw):
        super().__init__(**kw)
        self.inv = inv
        self.core_fonts_encoding = "windows-1252"  # for £ and €
        self.set_creation_date(datetime(2026, 1, 1, tzinfo=timezone.utc))  # reproducible files
        self.set_margins(15, 15)
        self.set_auto_page_break(True, margin=28)
        self.add_page()

    def header(self):
        if self.page_no() > 1:
            self.set_font("Helvetica", "I", 8)
            self.cell(0, 5, f"{self.inv['vendor']}  -  {self.inv['number']} (continued)",
                      new_x="LMARGIN", new_y="NEXT")
            self.ln(3)

    def footer(self):
        self.set_y(-20)
        self.set_font("Helvetica", "", 7)
        self.set_text_color(110)
        for line in self.inv.get("footer", []):
            self.cell(0, 3.5, line, align="C", new_x="LMARGIN", new_y="NEXT")
        if self.inv.get("page_numbers"):
            self.cell(0, 3.5, f"Page {self.page_no()} of {{nb}}", align="C")
        self.set_text_color(0)


def lines(pdf, rows, x=None, w=80, size=9, bold_first=False, align="L"):
    """Print rows of text starting at the current y; return the y below them."""
    for i, row in enumerate(rows):
        pdf.set_x(pdf.l_margin if x is None else x)
        pdf.set_font("Helvetica", "B" if bold_first and i == 0 else "", size)
        pdf.cell(w, size * 0.5, row, align=align, new_x="LMARGIN", new_y="NEXT")
    return pdf.get_y()


def pairs(pdf, rows, x, label_w=32, value_w=38, size=9):
    """Label/value rows (invoice number, dates); return the y below them."""
    for label, value in rows:
        if value is None:
            continue
        pdf.set_x(x)
        pdf.set_font("Helvetica", "", size)
        pdf.cell(label_w, 5, label)
        pdf.set_font("Helvetica", "B", size)
        pdf.cell(value_w, 5, value, new_x="LMARGIN", new_y="NEXT")
    return pdf.get_y()


def item_table(pdf, headings, rows, widths, aligns, **style):
    pdf.set_font("Helvetica", "", 9)
    with pdf.table(col_widths=widths, text_align=aligns, line_height=5.5, padding=1.2, **style) as table:
        table.row(headings)
        for row in rows:
            table.row(row)


def totals(pdf, rows, label_w=55, value_w=32, size=10):
    pdf.ln(3)
    for i, (label, value) in enumerate(rows):
        last = i == len(rows) - 1
        pdf.set_font("Helvetica", "B" if last else "", size)
        pdf.set_x(pdf.w - pdf.r_margin - label_w - value_w)
        pdf.cell(label_w, 6, label, align="R", border="T" if last else 0)
        pdf.cell(value_w, 6, value, align="R", border="T" if last else 0, new_x="LMARGIN", new_y="NEXT")


def notes(pdf, rows):
    pdf.ln(6)
    lines(pdf, rows, w=0, size=8.5)


def standard_totals(inv):
    sub, tax, total = inv["labels"]
    rows = [(sub, m(inv, inv["subtotal"]))]
    if inv["discount"]:
        rows.append((inv["discount_label"], "-" + m(inv, inv["discount"])))
    return rows + [(tax, m(inv, inv["tax"])), (total, m(inv, inv["total"]))]


def classic(inv):
    pdf = Doc(inv, format="A4")
    pdf.set_font("Helvetica", "B", 15 if len(inv["vendor"]) < 30 else 12)
    pdf.cell(120, 8, inv["vendor"])
    pdf.set_font("Helvetica", "B", 20)
    pdf.cell(0, 8, inv["title"], align="R", new_x="LMARGIN", new_y="NEXT")
    lines(pdf, inv["address"] + [f"{inv['tax_label']} {inv['tax_id']}"])
    pdf.ln(8)
    y = pdf.get_y()
    end_left = lines(pdf, ["Bill to"] + inv["bill_to"], bold_first=True)
    pdf.set_y(y)
    end_right = pairs(pdf, [("Invoice number", inv["number"]), ("Invoice date", fmt_date(inv, inv["date"])),
                            ("Due date", fmt_date(inv, inv["due"]))], x=120)
    pdf.set_y(max(end_left, end_right) + 8)
    item_table(pdf, ["Description", "Qty", f"Unit price ({inv['sym']})", f"Amount ({inv['sym']})"],
               [[d, qty(q, "en"), money(p, "en") if p.as_tuple().exponent >= -2 else f"{p:f}", money(a, "en")]
                for d, q, p, a in inv["lines"]],
               widths=(100, 18, 31, 31), aligns=("LEFT", "RIGHT", "RIGHT", "RIGHT"),
               borders_layout="HORIZONTAL_LINES", headings_style=FontFace(emphasis="BOLD", fill_color=225))
    totals(pdf, standard_totals(inv))
    notes(pdf, inv["notes"])
    return pdf


def band(inv):
    pdf = Doc(inv, format="Letter")
    pdf.set_fill_color(*inv["color"])
    pdf.rect(0, 0, pdf.w, 34, style="F")
    pdf.set_fill_color(255)
    pdf.set_text_color(255)
    pdf.set_xy(pdf.l_margin, 12)
    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(120, 9, inv["vendor"])
    pdf.set_y(9)
    lines(pdf, inv["address"], x=pdf.w - pdf.r_margin - 70, w=70, size=8, align="R")
    pdf.set_text_color(0)
    pdf.set_y(44)
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 8, "INVOICE", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)
    col = (pdf.w - pdf.l_margin - pdf.r_margin) / 3
    y = pdf.get_y()
    for i, (label, value) in enumerate((("Invoice #", inv["number"]), ("Invoice Date", fmt_date(inv, inv["date"])),
                                        ("Due Date", fmt_date(inv, inv["due"])))):
        pdf.set_xy(pdf.l_margin + i * col, y)
        pdf.set_font("Helvetica", "", 8)
        pdf.set_text_color(100)
        pdf.cell(col, 4, label.upper())
        pdf.set_xy(pdf.l_margin + i * col, y + 4)
        pdf.set_text_color(0)
        pdf.set_font("Helvetica", "B", 11)
        pdf.cell(col, 6, value)
    pdf.set_y(y + 16)
    y = pdf.get_y()
    end_left = lines(pdf, ["BILL TO"] + inv["bill_to"], bold_first=True)
    pdf.set_y(y)
    end_right = lines(pdf, ["SHIP TO", "Same as billing address"], x=pdf.l_margin + col * 1.5, bold_first=True)
    pdf.set_y(max(end_left, end_right) + 8)
    item_table(pdf, ["Item", "Qty", "Unit Price", "Line Total"],
               [[d, qty(q, "en"), m(inv, p), m(inv, a)] for d, q, p, a in inv["lines"]],
               widths=(104, 18, 32, 32), aligns=("LEFT", "CENTER", "RIGHT", "RIGHT"),
               borders_layout="NONE", cell_fill_color=(242, 242, 242), cell_fill_mode="ROWS",
               headings_style=FontFace(emphasis="BOLD", color=255, fill_color=inv["color"]))
    totals(pdf, standard_totals(inv))
    notes(pdf, inv["notes"])
    return pdf


def german(inv):
    inv["footer"] = [
        f"{inv['vendor']} · {' · '.join(inv['address'])} · Amtsgericht Hamburg HRB 000000",
        f"{inv['tax_label']} {inv['tax_id']} · Musterbank · IBAN DE00 0000 0000 0000 0000 00 · BIC MUSTDEXXXXX",
    ]
    pdf = Doc(inv, format="A4")
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 8, inv["vendor"], align="R", new_x="LMARGIN", new_y="NEXT")
    lines(pdf, inv["address"], x=110, w=85, size=9, align="R")
    pdf.set_y(48)
    pdf.set_font("Helvetica", "U", 7)
    pdf.cell(85, 4, f"{inv['vendor']} · {', '.join(inv['address'])}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)
    end = lines(pdf, inv["bill_to"], size=10)
    pdf.set_y(52)
    pairs(pdf, [("Rechnungsnummer", inv["number"]), ("Rechnungsdatum", fmt_date(inv, inv["date"])),
                ("Kundennummer", inv["customer_no"]), ("Leistungszeitraum", "Januar 2026")], x=120, label_w=36)
    pdf.set_y(end + 14)
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 8, f"Rechnung {inv['number']}", new_x="LMARGIN", new_y="NEXT")
    lines(pdf, ["Sehr geehrte Damen und Herren,", "wir berechnen Ihnen folgende Leistungen:"], w=0, size=10)
    pdf.ln(4)
    de = lambda x: money(x, "de") + " €"
    item_table(pdf, ["Pos.", "Beschreibung", "Menge", "Einheit", "Einzelpreis", "Gesamt"],
               [[str(i), d, qty(q, "de"), unit, de(p), de(a)]
                for i, (d, q, p, a, unit) in enumerate(inv["lines"], 1)],
               widths=(12, 76, 18, 20, 27, 27), aligns=("LEFT", "LEFT", "RIGHT", "LEFT", "RIGHT", "RIGHT"),
               borders_layout="HORIZONTAL_LINES", headings_style=FontFace(emphasis="BOLD"))
    sub, tax, total = inv["labels"]
    totals(pdf, [(sub, de(inv["subtotal"])), (tax, de(inv["tax"])), (total, de(inv["total"]))])
    notes(pdf, [f"Zahlbar bis zum {fmt_date(inv, inv['due'])} ohne Abzug.",
                "Bitte geben Sie bei der Zahlung die Rechnungsnummer an.", "",
                "Mit freundlichen Grüßen", inv["vendor"]])
    return pdf


def gst(inv):
    pdf = Doc(inv, format="A4")
    pdf.set_font("Helvetica", "B", 14)
    pdf.cell(0, 7, "TAX INVOICE", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 8)
    pdf.cell(0, 4, "(Original for Recipient)", align="C", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)
    vendor = "\n".join([inv["vendor"]] + inv["address"] + [f"GSTIN: {inv['tax_id']}", "State: Maharashtra (27)"])
    details = "\n".join([f"Invoice No.: {inv['number']}", f"Invoice Date: {fmt_date(inv, inv['date'])}",
                         f"Due Date: {fmt_date(inv, inv['due'])}", "Place of Supply: Maharashtra (27)",
                         "Reverse Charge: No"])
    pdf.set_font("Helvetica", "", 9)
    with pdf.table(col_widths=(100, 80), first_row_as_headings=False, line_height=5, padding=2, v_align="TOP") as t:
        t.row([vendor, details])
        t.row(["Bill To:\n" + "\n".join(inv["bill_to"]), "Ship To:\nSame as Bill To"])
    pdf.ln(5)
    item_table(pdf, ["S.No", "Description of Goods / Services", "HSN/SAC", "Qty", "Rate", "Amount"],
               [[str(i), d, hsn, qty(q, "en"), money(p, "in"), money(a, "in")]
                for i, (d, q, p, a, hsn) in enumerate(inv["lines"], 1)],
               widths=(12, 74, 22, 14, 28, 30), aligns=("CENTER", "LEFT", "CENTER", "RIGHT", "RIGHT", "RIGHT"),
               headings_style=FontFace(emphasis="BOLD", fill_color=235))
    half = money(inv["half_tax"], "in")
    totals(pdf, [("Taxable Value", money(inv["subtotal"], "in")), ("CGST @ 9%", half), ("SGST @ 9%", half),
                 ("Total Tax", money(inv["tax"], "in")), ("Grand Total (Rs.)", money(inv["total"], "in"))])
    notes(pdf, [f"Amount in words: {inv['words']}", "All amounts in Indian Rupees (INR).",
                "Bank: Sample Bank, A/c No. 000000000000, IFSC SAMP0000000", "",
                f"For {inv['vendor']}", "", "Authorised Signatory"])
    return pdf


def simple(inv):
    pdf = Doc(inv, format="A4")
    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(0, 9, inv["vendor"], new_x="LMARGIN", new_y="NEXT")
    lines(pdf, inv["address"] + [f"{inv['tax_label']} {inv['tax_id']}"])
    pdf.ln(8)
    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 7, f"Invoice {inv['number']}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)
    lines(pdf, ["To:"] + inv["bill_to"], size=10, bold_first=True)
    pdf.ln(6)
    item_table(pdf, ["Description", "Quantity", "Rate", "Amount"],
               [[d, qty(q, "en"), money(p, "en"), money(a, "en")] for d, q, p, a in inv["lines"]],
               widths=(100, 24, 28, 28), aligns=("LEFT", "RIGHT", "RIGHT", "RIGHT"),
               borders_layout="SINGLE_TOP_LINE", headings_style=FontFace(emphasis="BOLD"))
    totals(pdf, standard_totals(inv))
    notes(pdf, inv["notes"])
    return pdf


def expected(inv):
    num = lambda x: int(x) if x == x.to_integral_value() else float(x)
    return {
        "vendor_name": inv["vendor"],
        "vendor_tax_id": inv.get("tax_id"),
        "invoice_number": inv["number"],
        "invoice_date": inv["date"].isoformat() if inv["date"] else None,
        "due_date": inv["due"].isoformat() if inv["due"] else None,
        "currency": inv["currency"],
        "line_items": [{"description": d, "quantity": num(q), "unit_price": float(p), "amount": float(a)}
                       for d, q, p, a, *_ in inv["lines"]],
        "subtotal": float(inv["subtotal"]),
        "discount": float(inv["discount"]),
        "tax_rate": num(D(inv["tax_rate"])),
        "tax_amount": float(inv["tax"]),
        "total": float(inv["total"]),
        # What the validator should say: only the two deliberately broken invoices need review.
        "status": "needs_review" if inv.get("subtotal_error") or not inv["date"] else "ok",
    }


def main():
    layouts = {"classic": classic, "band": band, "german": german, "gst": gst, "simple": simple}
    truth = {}
    for inv in INVOICES:
        compute(inv)
        if "words" in inv:
            assert inv["total"] == D("180658.00"), "update the amount in words"
        layouts[inv["layout"]](inv).output(str(HERE / inv["file"]))
        truth[inv["file"]] = expected(inv)
        print(f"{inv['file']:<28} {inv['currency']} {inv['total']:>10}  ({len(inv['lines'])} lines)")
    (HERE / "expected.json").write_text(json.dumps(truth, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
