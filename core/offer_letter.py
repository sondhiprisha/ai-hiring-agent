"""
Whiteboard step 8: Generate offer letter (SMTP).

Correction to the whiteboard: SMTP only SENDS email; it doesn't generate
anything. So this step is two parts:
  1. generate the letter as a PDF from a fixed template (fpdf2)
  2. send it with SMTP (core/mailer.py)
The letter text is a template on purpose, not AI-written: an offer letter is a
legal document, and an LLM must not invent salary terms or clauses.
"""
import re
from datetime import date
from pathlib import Path

from fpdf import FPDF

from core import config


def _latin1(s: str) -> str:
    # Core PDF fonts are Latin-1 only. Replace common unicode punctuation.
    s = (s.replace("’", "'").replace("‘", "'").replace("“", '"')
          .replace("”", '"').replace("–", "-").replace("—", "-")
          .replace("₹", "INR "))
    return s.encode("latin-1", errors="replace").decode("latin-1")


def offer_text(candidate_name: str, position: str, annual_ctc: str, joining_date: date,
               reporting_to: str, location: str, accept_by: date) -> list[str]:
    return [
        f"Dear {candidate_name},",
        f"We are delighted to offer you the position of {position} at {config.COMPANY_NAME}. "
        f"This letter sets out the main terms of our offer.",
        f"1. Position: {position}, reporting to {reporting_to}.",
        f"2. Compensation: Annual CTC of {annual_ctc}. A detailed salary break-up will be shared "
        f"with your appointment letter.",
        f"3. Date of joining: {joining_date:%d %B %Y}.",
        f"4. Work location: {location}.",
        "5. This offer is subject to satisfactory verification of your documents, references and "
        "background, and to your signing the company's employment agreement.",
        f"Please confirm your acceptance by replying to this email on or before {accept_by:%d %B %Y}, "
        f"after which this offer will lapse.",
        "We look forward to welcoming you to the team.",
    ]


def generate_offer_pdf(candidate: dict, position: str, annual_ctc: str, joining_date: date,
                       reporting_to: str, location: str, accept_by: date) -> Path:
    pdf = FPDF(format="A4")
    pdf.set_margins(20, 20, 20)
    pdf.add_page()

    pdf.set_font("Helvetica", "B", 16)
    pdf.cell(0, 9, _latin1(config.COMPANY_NAME), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 9)
    pdf.cell(0, 5, _latin1(config.COMPANY_ADDRESS), new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)
    pdf.line(20, pdf.get_y(), 190, pdf.get_y())
    pdf.ln(6)

    pdf.set_font("Helvetica", "", 11)
    pdf.cell(0, 6, f"Date: {date.today():%d %B %Y}", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    pdf.set_font("Helvetica", "B", 13)
    pdf.cell(0, 8, "Letter of Offer", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(2)

    pdf.set_font("Helvetica", "", 11)
    for para in offer_text(candidate["name"], position, annual_ctc, joining_date,
                           reporting_to, location, accept_by):
        pdf.multi_cell(0, 6, _latin1(para), new_x="LMARGIN", new_y="NEXT")
        pdf.ln(2)

    pdf.ln(6)
    pdf.cell(0, 6, "Sincerely,", new_x="LMARGIN", new_y="NEXT")
    pdf.ln(10)
    pdf.set_font("Helvetica", "B", 11)
    pdf.cell(0, 6, _latin1(config.HR_NAME), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 11)
    pdf.cell(0, 6, _latin1(config.COMPANY_NAME), new_x="LMARGIN", new_y="NEXT")

    pdf.ln(12)
    pdf.set_font("Helvetica", "I", 10)
    pdf.multi_cell(0, 5, "Accepted by: ______________________    Date: ______________",
                   new_x="LMARGIN", new_y="NEXT")

    safe = re.sub(r"[^A-Za-z0-9]+", "_", candidate["name"]).strip("_")
    path = Path(config.OFFER_DIR) / f"Offer_{safe}_{candidate['id']}.pdf"
    pdf.output(str(path))
    return path


def offer_email_body(candidate_name: str, position: str, accept_by: date) -> str:
    return (
        f"Dear {candidate_name},\n\n"
        f"Congratulations! Following your interview, we are pleased to offer you the position of "
        f"{position} at {config.COMPANY_NAME}.\n\n"
        f"Your offer letter is attached. Please review it and reply to confirm your acceptance "
        f"by {accept_by:%d %B %Y}.\n\n"
        f"Regards,\n{config.HR_NAME}\n{config.COMPANY_NAME}"
    )
