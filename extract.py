#!/usr/bin/env python3
"""Turn PDF invoices into validated, structured data (JSON + CSV).

  python3 extract.py --backend claude-cli samples/
  LLM_BASE_URL=https://api.openai.com/v1 LLM_MODEL=<model> LLM_API_KEY=<your key> \\
      python3 extract.py --backend openai path/to/invoices/

Writes out/invoices.json, out/invoices.csv (one row per invoice) and out/line_items.csv.
Needs only Python 3.10+ and `pdftotext` (poppler-utils).
"""
import argparse
import csv
import json
import os
import subprocess
import sys
import tempfile
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from validate import validate

FIELDS = ["vendor_name", "vendor_tax_id", "invoice_number", "invoice_date", "due_date", "currency",
          "subtotal", "discount", "tax_rate", "tax_amount", "total"]
ITEM_FIELDS = ["description", "quantity", "unit_price", "amount"]

NUMBER, TEXT = {"type": "number"}, {"type": "string"}
OPTIONAL_TEXT, OPTIONAL_NUMBER = {"type": ["string", "null"]}, {"type": ["number", "null"]}
SCHEMA = {
    "type": "object",
    "properties": {
        "vendor_name": TEXT,
        "vendor_tax_id": OPTIONAL_TEXT,
        "invoice_number": TEXT,
        "invoice_date": OPTIONAL_TEXT,
        "due_date": OPTIONAL_TEXT,
        "currency": TEXT,
        "line_items": {"type": "array", "items": {
            "type": "object", "properties": {"description": TEXT, "quantity": NUMBER, "unit_price": NUMBER,
                                             "amount": NUMBER},
            "required": ITEM_FIELDS}},
        "subtotal": NUMBER,
        "discount": NUMBER,
        "tax_rate": OPTIONAL_NUMBER,
        "tax_amount": NUMBER,
        "total": NUMBER,
    },
    "required": FIELDS[:6] + ["line_items"] + FIELDS[6:],
}

SYSTEM = "You extract data from invoices. You reply with one JSON object and nothing else."

PROMPT = """Extract the data from the invoice below. Reply with only a JSON object (no code fences, no comments)
that matches this JSON Schema:

<<SCHEMA>>

Rules:
- Copy what is printed. Never correct, recalculate or fill in values, even if the arithmetic looks wrong.
- Use null for a field that is not printed on the invoice. Do not work out a missing date from payment terms.
- vendor_* fields describe the business that issued the invoice, not the customer.
- vendor_tax_id: the vendor's VAT / GST / ABN / sales-tax registration number as printed but without
  its label ("GB 123 4567 89", not "VAT Reg. No. GB 123 4567 89"), or null.
- Dates as YYYY-MM-DD. Read day/month order the way the invoice's country writes dates
  (03/09/2026 on a US invoice is 2026-03-09; 12/02/2026 on a UK or Australian invoice is 2026-02-12).
- currency: ISO 4217 code (GBP, USD, EUR, INR, ...). Work out which dollar from the vendor's country.
- Numbers are JSON numbers with a dot as decimal separator and no thousands separators or symbols
  (German "1.234,56" -> 1234.56; Indian "1,23,456.00" -> 123456.00).
- line_items: every billable line, in order. description is the item text exactly as printed, without
  values that have their own column (item codes, HSN/SAC codes, units).
- subtotal: the printed total before discount and tax.
- discount: total discount as a positive number, 0 if there is none.
- tax_rate: total tax percentage (20 for 20%). If tax is split (e.g. CGST 9% + SGST 9%), add the parts;
  tax_amount is then the sum of the parts.

Invoice text (from the PDF, layout preserved):
<<<
<<TEXT>>
>>>"""


def pdf_text(path):
    return subprocess.run(["pdftotext", "-layout", str(path), "-"],
                          capture_output=True, text=True, check=True).stdout


def ask_openai(prompt):
    """Any OpenAI-compatible chat-completions endpoint (OpenAI, OpenRouter, Ollama, LM Studio, vLLM...)."""
    url = os.environ["LLM_BASE_URL"].rstrip("/") + "/chat/completions"
    body = {"model": os.environ["LLM_MODEL"], "temperature": 0,
            "messages": [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}]}
    headers = {"Content-Type": "application/json"}
    if os.environ.get("LLM_API_KEY"):
        headers["Authorization"] = "Bearer " + os.environ["LLM_API_KEY"]
    request = urllib.request.Request(url, json.dumps(body).encode(), headers)
    with urllib.request.urlopen(request, timeout=300) as response:
        return json.load(response)["choices"][0]["message"]["content"]


def ask_claude_cli(prompt):
    """The locally installed, logged-in `claude` CLI in print mode: a clean session with no tools,
    no local settings or CLAUDE.md files and no MCP servers. Set CLAUDE_MODEL to pick a model."""
    cmd = ["claude", "-p", "--output-format", "json", "--system-prompt", SYSTEM, "--tools", "",
           "--setting-sources", "", "--strict-mcp-config", "--no-session-persistence", "--disable-slash-commands"]
    if os.environ.get("CLAUDE_MODEL"):
        cmd += ["--model", os.environ["CLAUDE_MODEL"]]
    run = subprocess.run(cmd, input=prompt, capture_output=True, text=True, timeout=600,
                         cwd=tempfile.gettempdir())
    try:
        reply = json.loads(run.stdout)
    except json.JSONDecodeError:
        raise RuntimeError(f"claude exited with {run.returncode}: {(run.stderr or run.stdout)[:300]}")
    if reply.get("is_error"):
        raise RuntimeError(f"claude: {reply.get('result')}")
    return reply["result"]


BACKENDS = {"openai": ask_openai, "claude-cli": ask_claude_cli}


def parse_json(reply):
    data = json.loads(reply[reply.find("{"): reply.rfind("}") + 1])
    if not isinstance(data, dict):
        raise ValueError("expected a JSON object")
    return data


def extract(path, ask):
    """One PDF in, one validated record out. Failures become a needs_review record, never a crash."""
    record = {"file": path.name}
    try:
        prompt = PROMPT.replace("<<SCHEMA>>", json.dumps(SCHEMA)).replace("<<TEXT>>", pdf_text(path).strip())
        try:
            data = parse_json(ask(prompt))
        except ValueError as e:  # one retry on invalid JSON
            data = parse_json(ask(prompt + f"\n\nYour previous reply was not valid JSON ({e}). "
                                           "Reply with the JSON object only."))
        record.update({f: data.get(f) for f in FIELDS})
        record["line_items"] = [{f: item.get(f) for f in ITEM_FIELDS}
                                for item in data.get("line_items") or [] if isinstance(item, dict)]
        issues = validate(record)
    except Exception as e:
        issues = [f"extraction failed: {e}"]
    return {"file": path.name, "status": "needs_review" if issues else "ok", "issues": issues,
            **{k: v for k, v in record.items() if k != "file"}}


def csv_values(row, keys):
    """Money with at least two decimals (494.00, not 494.0; 0.085 stays 0.085) for spreadsheets."""
    money = {"subtotal", "discount", "tax_amount", "total", "unit_price", "amount"}
    def fmt(k, v):
        if k in money and isinstance(v, (int, float)) and not isinstance(v, bool):
            return f"{v:.2f}" if round(v, 2) == v else str(v)
        return v
    return [fmt(k, row.get(k)) for k in keys]


def write_outputs(records, out):
    out.mkdir(parents=True, exist_ok=True)
    (out / "invoices.json").write_text(json.dumps(records, indent=2, ensure_ascii=False) + "\n")
    with open(out / "invoices.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["file", "status", "issues", *FIELDS, "line_item_count"])
        for r in records:
            w.writerow([r["file"], r["status"], "; ".join(r["issues"]), *csv_values(r, FIELDS),
                        len(r.get("line_items") or [])])
    with open(out / "line_items.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["file", "invoice_number", "line", *ITEM_FIELDS])
        for r in records:
            for n, item in enumerate(r.get("line_items") or [], 1):
                w.writerow([r["file"], r.get("invoice_number"), n, *csv_values(item, ITEM_FIELDS)])


def main():
    here = Path(__file__).parent
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="*", default=[str(here / "samples")], help="PDF files or folders")
    ap.add_argument("--backend", choices=BACKENDS, required=True)
    ap.add_argument("--out", default=str(here / "out"), help="output folder (default: out/)")
    ap.add_argument("--workers", type=int, default=4, help="invoices processed in parallel")
    args = ap.parse_args()

    if args.backend == "openai" and not (os.environ.get("LLM_BASE_URL") and os.environ.get("LLM_MODEL")):
        sys.exit("Set LLM_BASE_URL and LLM_MODEL (and LLM_API_KEY if your endpoint needs one).")
    pdfs = sorted(p for arg in map(Path, args.paths)
                  for p in (arg.glob("*.pdf") if arg.is_dir() else [arg]) if p.suffix.lower() == ".pdf")
    if not pdfs:
        sys.exit("No PDF files found.")

    ask = BACKENDS[args.backend]
    with ThreadPoolExecutor(args.workers) as pool:
        records = list(pool.map(lambda p: extract(p, ask), pdfs))
    write_outputs(records, Path(args.out))

    for r in records:
        print(f"{r['file']:<30} {r['status']:<13} {'; '.join(r['issues'])}")
    ok = sum(r["status"] == "ok" for r in records)
    print(f"\n{len(records)} invoices: {ok} ok, {len(records) - ok} need review. Output in {args.out}/")


if __name__ == "__main__":
    main()
