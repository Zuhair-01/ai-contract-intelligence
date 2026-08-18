"""Generates synthetic contract PDFs for demonstration.

All companies, values, and terms are fictional. Deterministic (seeded) for a
reproducible demo. Deliberately varies structure/completeness across
contracts so extraction has real gaps to report (missing_fields), not a
uniform, artificially-easy dataset.
"""
import random
from datetime import date, timedelta
from pathlib import Path

from fpdf import FPDF

random.seed(7)

OUT_DIR = Path(__file__).parent.parent / "data" / "sample_contracts"
OUT_DIR.mkdir(parents=True, exist_ok=True)

COMPANY = "Northline Holdings Inc."  # the fictional contracting company across all sample contracts

SUPPLIERS = [
    "Cedarline IT Hardware", "Vantage Legal Partners", "Solstice Marketing Group",
    "Anchor Logistics Co", "Meridian Office Supplies", "Prime Facilities Management",
    "Beacon HR Consulting", "Northbridge Cloud Services"
]

CONTRACT_TYPES = ["Software License Agreement", "Master Service Agreement",
                   "Supply Contract", "Consulting Retainer", "Facilities Lease"]

DEPARTMENTS = ["Engineering", "Procurement", "Finance", "IT & Security", "Marketing"]

PAYMENT_TERMS = ["Net 30 from invoice date", "Net 45 from invoice date",
                  "50% upfront, 50% on delivery", "Monthly in advance"]

OBLIGATIONS_POOL = [
    "Supplier shall maintain 99.5% uptime for hosted services.",
    "Company shall provide 30 days written notice prior to termination.",
    "Supplier shall carry general liability insurance of at least $1,000,000.",
    "Both parties shall keep proprietary information confidential for 3 years post-termination.",
    "Supplier shall deliver monthly performance reports by the 5th business day.",
    "Company shall pay a late fee of 1.5% per month on overdue invoices.",
]


def rand_date(start: date, end: date) -> date:
    return start + timedelta(days=random.randint(0, (end - start).days))


def build_contract(i: int, completeness: str) -> dict:
    """completeness: 'full' | 'partial' | 'sparse' -- controls how much of the
    schema the generated text actually states, so extraction has real gaps."""
    supplier = random.choice(SUPPLIERS)
    ctype = random.choice(CONTRACT_TYPES)
    dept = random.choice(DEPARTMENTS)
    start = rand_date(date(2024, 1, 1), date(2026, 6, 1))
    term_days = random.choice([365, 730, 1095])
    end = start + timedelta(days=term_days)
    value = round(random.uniform(15000, 620000), 2)
    auto_renew = random.random() < 0.4
    payment = random.choice(PAYMENT_TERMS)
    obligations = random.sample(OBLIGATIONS_POOL, k=random.randint(2, 4))
    contract_number = f"NL-{2024 + i % 3}-{1000 + i}"

    return {
        "contract_number": contract_number,
        "supplier": supplier,
        "type": ctype,
        "department": dept,
        "start": start,
        "end": end,
        "value": value,
        "auto_renew": auto_renew,
        "payment_terms": payment,
        "obligations": obligations,
        "completeness": completeness
    }


def render_pdf(c: dict, path: Path):
    pdf = FPDF()
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 10, c["type"].upper(), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    pdf.cell(0, 6, "SYNTHETIC DEMONSTRATION DOCUMENT -- NOT A REAL CONTRACT", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    def mc(text: str, line_h: int = 6):
        # multi_cell in this fpdf2 version doesn't reset x to the left margin
        # afterward, which starves the next call of width. Reset explicitly.
        pdf.set_x(pdf.l_margin)
        pdf.multi_cell(0, line_h, text)

    pdf.set_font("Helvetica", "", 11)
    mc(f"Contract Number: {c['contract_number']}")

    # Vary what's actually stated in the text based on completeness, so the
    # extractor genuinely has to report missing_fields on some documents.
    mc(f'This agreement is entered into between {COMPANY} ("Company") and '
       f'{c["supplier"]} ("Supplier").')

    if c["completeness"] in ("full", "partial"):
        mc(f"Effective Date: {c['start'].isoformat()}")
        mc(f"Expiration Date: {c['end'].isoformat()}")

    if c["completeness"] == "full":
        mc(f"Total Contract Value: ${c['value']:,.2f} USD")
        mc(f"Responsible Department: {c['department']}")
        mc(f"Payment Terms: {c['payment_terms']}")
        renewal = ("This agreement shall automatically renew for successive one-year terms "
                   "unless either party provides written notice of non-renewal at least 60 "
                   "days prior to the expiration date.") if c["auto_renew"] else \
                  "This agreement shall terminate on the expiration date unless renewed by mutual written agreement."
        mc(f"Renewal Terms: {renewal}")
    elif c["completeness"] == "partial":
        # value stated in prose without a clean "Total Contract Value:" label,
        # a realistic case where extraction may or may not catch it
        mc(f"The Supplier shall be compensated approximately ${c['value']:,.0f} "
           f"over the term of this agreement, payable per the schedule agreed "
           f"between the parties.")
    # 'sparse' contracts intentionally omit value, department, and renewal language entirely

    pdf.ln(2)
    pdf.set_x(pdf.l_margin)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 6, "Obligations", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 11)
    for ob in c["obligations"]:
        mc(f"- {ob}")

    pdf.ln(4)
    pdf.set_font("Helvetica", "I", 9)
    mc("This document was generated for demonstration purposes only. All parties, "
       "values, and terms are fictional.", line_h=5)

    pdf.output(str(path))


def main():
    completeness_cycle = ["full", "full", "partial", "sparse"]
    for i in range(12):
        c = build_contract(i, completeness_cycle[i % len(completeness_cycle)])
        filename = f"{c['contract_number']}_{c['supplier'].replace(' ', '_')}.pdf"
        path = OUT_DIR / filename
        render_pdf(c, path)
        print(f"wrote {path} (completeness={c['completeness']})")

    print(f"\n{12} synthetic contract PDFs written to {OUT_DIR}")
    print("All parties, values, and terms are fictional, generated for demonstration purposes only.")


if __name__ == "__main__":
    main()
