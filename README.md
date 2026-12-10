# Invoice extractor: PDF invoices to checked spreadsheet data

If someone in your business copies invoice details from PDFs into a spreadsheet or accounting system, this tool does that step for you. It also tells you which invoices a person should look at before they are paid.

## The problem

Typing invoices in by hand is slow, and the mistakes are easy to miss: a mistyped total, a supplier's subtotal that doesn't match its own line items, or an invoice with no date that later breaks a payment schedule. Every supplier uses a different layout, so a fixed template doesn't work for long.

## What it does

1. Reads each PDF invoice, whatever the layout, including invoices that run over several pages.
2. Pulls out the supplier name and tax number, invoice number, invoice and due dates, currency, every line item (description, quantity, unit price, amount), subtotal, discount, tax rate, tax amount and total.
3. Converts formats to one standard. `03/09/2026` on a US invoice becomes `2026-03-09` (9 March). `12/02/2026` on an Australian one becomes `2026-02-12` (12 February). German `1.658,60 €` becomes `1658.60` EUR, and Indian `1,53,100.00` becomes `153100.00` INR.
4. Checks the result: the line items must add up to the subtotal, the totals must add up, and the dates and currency must be valid.
5. Gives you two spreadsheets (CSV) and a JSON file. Each invoice is marked **ok** or **needs_review**, with the reason in plain words.

It copies what is printed and never "fixes" a supplier's numbers, so a supplier's mistake shows up as a flag instead of disappearing into your books.

## Sample output

This is a real run on the 8 sample invoices in [`samples/`](samples/). They are fictional companies, made up for this demo, in 7 countries and 5 different layouts. The run took about 15 seconds. Full output: [`out/invoices.csv`](out/invoices.csv), [`out/line_items.csv`](out/line_items.csv), [`out/invoices.json`](out/invoices.json).

| Sample | Supplier | Invoice no. | Invoice date | Currency | Subtotal | Tax | Total | Status |
|---|---|---|---|---|---:|---:|---:|---|
| 01 UK, VAT 20% | Harbour Lane Print Co. Ltd | HLP-2026-0142 | 2026-03-14 | GBP | 494.00 | 98.80 | 592.80 | ok |
| 02 US, sales tax 8.25% | Lone Mesa Office Supply LLC | LM-58213 | 2026-03-09 | USD | 1,324.69 | 109.29 | 1,433.98 | ok |
| 03 Germany, MwSt 19% | Nordlicht Werkstatt GmbH | RE-2026-0317 | 2026-02-03 | EUR | 1,658.60 | 315.13 | 1,973.73 | ok |
| 04 India, GST 18% (CGST + SGST) | Sahyadri Office Systems Pvt. Ltd. | SOS/2025-26/0891 | 2026-01-05 | INR | 153,100.00 | 27,558.00 | 180,658.00 | ok |
| 05 Australia, 2 pages, 40 lines | Cobalt Ridge Electrical Wholesale Pty Ltd | CR-104877 | 2026-02-12 | AUD | 13,730.95 | 1,373.10 | 15,104.05 | ok |
| 06 Canada, 10% discount (180.00) | Maple Hollow Coffee Roasters Inc. | MH-2026-077 | 2026-02-20 | CAD | 1,799.98 | 81.00 | 1,700.98 | ok |
| 07 UK, arithmetic error | Thistle & Pine Cleaning Services Ltd | INV-3381 | 2026-02-28 | GBP | 1,300.00 | 260.00 | 1,560.00 | **needs_review** |
| 08 New Zealand, no date | Orchard Byte Web Services Ltd | OB-0219 | *(blank)* | NZD | 831.50 | 124.73 | 956.23 | **needs_review** |

The line-items file has one row per invoice line, ready for a second sheet or table:

| file | invoice_number | line | description | quantity | unit_price | amount |
|---|---|---:|---|---:|---:|---:|
| 01_uk_vat.pdf | HLP-2026-0142 | 1 | A5 flyers, 350gsm silk, double-sided | 2000 | 0.085 | 170.00 |
| 01_uk_vat.pdf | HLP-2026-0142 | 2 | Business cards, 400gsm matt | 500 | 0.12 | 60.00 |
| 01_uk_vat.pdf | HLP-2026-0142 | 3 | Roller banner 850 x 2000 mm | 2 | 64.50 | 129.00 |

## What the checks caught

Two of the samples contain deliberate problems. Both were flagged, and the six clean invoices passed.

**07, overcharged cleaning invoice.** The four lines add up to £1,240.00, but the invoice prints a subtotal of £1,300.00 and charges VAT on that. Paying it as printed would overpay by £72.00 (£60 plus £12 VAT). The `issues` column says:

> line items add up to 1240.00, but the subtotal is 1300.00

**08, invoice with no date.** There is no invoice date or due date anywhere on the page, only "Payment terms: 14 days". The date is left blank instead of being guessed, and the invoice is flagged:

> missing invoice_date

Every invoice gets these checks:

- line items add up to the subtotal (to within 0.01)
- subtotal − discount + tax = total (to within 0.01)
- quantity × unit price = line amount, for each line
- invoice and due dates are real calendar dates, and the due date is not before the invoice date
- the currency is a valid ISO 4217 code (GBP, USD, EUR, INR...)
- supplier name, invoice number, invoice date, currency, subtotal, total and at least one line item are present

If the AI model's reply can't be read, the invoice is also marked needs_review ("extraction failed: ...") instead of stopping the batch.

## Measured accuracy

`score.py` compares every extracted value with a hand-checked answer key ([`samples/expected.json`](samples/expected.json)): 88 invoice-level values (11 fields × 8 invoices) and 276 line-item values (69 lines × 4 fields).

| Model (via `claude-cli`) | Invoice-level fields | Line-item fields | All fields | ok / needs_review correct |
|---|---:|---:|---:|---:|
| Claude Sonnet 5.5 (`out/` above) | 88/88 | 276/276 | 364/364 (100%) | 8/8 |
| Claude Haiku 5.5 | 88/88 | 276/276 | 364/364 (100%) | 8/8 |

What these numbers do and don't mean:

- The 8 samples are synthetic text PDFs made for this demo. Real invoices are messier: scans, stamps, handwriting, odd layouts.
- The first run scored 99.5% (Sonnet) and 98.4% (Haiku). The misses were shortened item descriptions ("5 lb bag" dropped) and a tax number returned with its "ABN" label. I fixed the instruction wording once, and the table shows the rerun. The samples were therefore used both to tune and to measure, which flatters the result.
- On a real job I measure accuracy on a sample of your own invoices first, with the same scoring script, and report the numbers before anything goes live.

## Where the data goes

The tool writes plain CSV and JSON files, so it connects to most systems:

- **Google Sheets**: File → Import the two CSV files into an "Invoices" tab and a "Line items" tab. For a hands-off setup, a scheduled job adds new rows through the Sheets API.
- **Airtable**: import the CSVs as two tables and link them on `invoice_number`.
- **CRM or accounting software**: most accept a CSV import. For automatic posting, each record in `invoices.json` maps onto the system's API, and `needs_review` invoices are held back until someone approves them.
- **n8n (self-hosted) or similar**: new PDF arrives (email attachment or shared folder) → an Execute Command step runs `extract.py` → read `out/invoices.json` → `ok` invoices go to the sheet or accounting system, `needs_review` invoices go to a person by email or Slack.

The connection to your own systems is set up per client. This demo stops at the files.

## Privacy

- It runs on your own computer or server, under your own AI model account and key. Invoices are sent only to the model provider you choose, under your agreement with that provider. Nothing is sent to me.
- The tool keeps nothing apart from the output files you ask for. It has no database, analytics or logging service.
- API keys are read from environment variables when the tool runs and are never written to a file.
- For documents that must not leave your network, it can use a model running on your own machine (for example through Ollama). Accuracy then depends on that model, so measure it first.

## Need this for your documents?

The same approach works for receipts, purchase orders, delivery notes, bank statements and other forms. Each one needs its own field list, instructions and checks.

**Contact:** [jaypokale.me/automation](https://jaypokale.me/automation)

---

## Technical notes

**Requirements:** Python 3.10+ and `pdftotext` from poppler (`apt install poppler-utils`, `brew install poppler`). The extractor uses only the Python standard library.

```bash
# 1. Claude Code CLI backend: uses your logged-in `claude` CLI (no API key in this tool)
python3 extract.py --backend claude-cli samples/
CLAUDE_MODEL=sonnet python3 extract.py --backend claude-cli samples/   # the run committed in out/

# 2. Any OpenAI-compatible chat-completions endpoint, configured only through environment variables
export LLM_BASE_URL=https://api.openai.com/v1      # or https://openrouter.ai/api/v1, http://localhost:11434/v1 (Ollama)
export LLM_MODEL=<model name>
export LLM_API_KEY=<your key>                      # not needed for a local Ollama
python3 extract.py --backend openai path/to/invoices/

# Options: --out DIR (default out/), --workers N (default 4 invoices in parallel)

python3 score.py            # accuracy of out/invoices.json against samples/expected.json
python3 -m unittest         # 14 unit tests for the checks (no model calls)
```

**How it works:** `pdftotext -layout` turns each PDF into text with its columns preserved. The text, a JSON Schema and extraction rules go to the model in one prompt (`SCHEMA` and `PROMPT` in `extract.py`, the only place they are defined). The reply is parsed as JSON, with one retry if it isn't valid JSON. `validate.py` runs the checks, and the results are written to `out/`. The `claude-cli` backend runs `claude -p --output-format json` as a clean session with no tools, no local settings or CLAUDE.md files and no MCP servers.

| File | What |
|---|---|
| `extract.py` | PDF → text → model → JSON → checks → `out/` (both backends) |
| `validate.py` | The checks, as plain functions |
| `score.py` | Field-by-field comparison with the answer key |
| `tests/test_validate.py` | Unit tests for the checks |
| `samples/make_samples.py` | Generates the 8 sample PDFs and `expected.json` (needs `fpdf2`) |
| `out/` | Output of the committed run |

**Output fields:** `file, status, issues, vendor_name, vendor_tax_id, invoice_number, invoice_date, due_date, currency, subtotal, discount, tax_rate, tax_amount, total, line_item_count`. In `line_items.csv`: `file, invoice_number, line, description, quantity, unit_price, amount`. Dates are `YYYY-MM-DD`. Amounts use a dot as the decimal separator and no thousands separators. `discount` is 0 when there is none.

**Regenerate the samples:**

```bash
python3 -m venv .venv && .venv/bin/pip install fpdf2
.venv/bin/python samples/make_samples.py
```

**Limits of this demo:**

- Text PDFs only. Scanned invoices need an OCR step first (for example `ocrmypdf`).
- One invoice per PDF.
- `tax_rate` is one combined rate. Invoices that mix tax rates still get the totals check, but the rate column is only informational for them.
- The quantity × price check assumes no per-line discounts.
