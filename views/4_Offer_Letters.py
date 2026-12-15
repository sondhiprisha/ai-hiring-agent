"""Step 8: generate the offer letter (PDF), review, send (SMTP).
Actions resume the candidate's LangGraph workflow (prepare_offer / send_offer)."""
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import streamlit as st

from core import config, db, ui, workflow

ui.setup_page("Offer Letters", "✉️")
ui.page_header("Offer Letters",
               "Generate a PDF offer letter for each selected candidate, review it, and send it.",
               step=4)
if not ui.db_ok():
    st.stop()
job = ui.job_selector()
if not job:
    st.stop()

selected = db.list_candidates(job["id"], ["selected"])
ui.section("Selected after interview", len(selected), subtitle="Enter the offer terms, review the PDF, then send it.")
if not selected:
    ui.empty_state("No selected candidates yet. Mark candidates as Selected on the Interviews page.")

for c in selected:
    step = workflow.current_step(c["id"])  # prepare_offer or send_offer
    offer = db.get_offer(c["id"]) if step == "send_offer" else None
    with ui.card(f"offer_{c['id']}"):
        ui.candidate_card(c)
        with st.form(f"offer_{c['id']}"):
            col1, col2 = st.columns(2)
            position = col1.text_input("Position", value=(offer or {}).get("position") or job["title"])
            ctc = col2.text_input("Annual CTC", value=(offer or {}).get("annual_ctc") or "",
                                  placeholder="e.g. INR 8,00,000")
            joining = col1.date_input("Joining date", value=(offer or {}).get("joining_date")
                                      or date.today() + timedelta(days=30))
            accept_by = col2.date_input("Accept by", value=date.today() + timedelta(days=7))
            reporting = col1.text_input("Reports to", value="Engineering Manager")
            location = col2.text_input("Work location", value=config.COMPANY_ADDRESS)
            label = "Revise and regenerate PDF" if offer else "Generate offer letter PDF"
            if st.form_submit_button(label, type="secondary" if offer else "primary",
                                     icon=":material/picture_as_pdf:"):
                if not ctc.strip():
                    st.error("Enter the CTC. The letter never guesses salary.")
                else:
                    # first offer: resumes prepare_offer; revision: loops send_offer -> prepare_offer
                    ui.run_step(workflow.prepare_offer, c["id"], position, ctc.strip(), joining,
                                accept_by, reporting, location)

        if offer and offer.get("pdf_path") and Path(offer["pdf_path"]).exists():
            pdf_bytes = Path(offer["pdf_path"]).read_bytes()
            d1, d2, _ = st.columns([1.2, 1.6, 2])
            d1.download_button("Download / review PDF", pdf_bytes, icon=":material/download:",
                               file_name=Path(offer["pdf_path"]).name, mime="application/pdf",
                               key=f"dl_{c['id']}", width="stretch")
            if not c.get("email"):
                st.error("No email on file for this candidate.")
            elif d2.button(f"Send offer to {(c.get('name') or 'candidate').split()[0]}", key=f"send_{c['id']}", type="primary", help=f"Emails the PDF to {c['email']}",
                           icon=":material/send:", width="stretch"):
                ui.run_step(workflow.send_offer, c["id"])
        ui.workflow_history(c["id"])

offered = db.list_candidates(job["id"], ["offered"])
ui.section("Offers sent", len(offered), subtitle="Offer letters already emailed to candidates.")
if not offered:
    ui.empty_state("No offers sent yet.")
else:
    rows = []
    for c in offered:
        o = db.get_offer(c["id"]) or {}
        joining, sent = o.get("joining_date"), o.get("sent_at")
        rows.append({"Candidate": c.get("name"), "Email": c.get("email"),
                     "Position": o.get("position"), "Annual CTC": o.get("annual_ctc"),
                     "Joining": f"{joining:%d %b %Y}" if joining else "-",
                     "Sent": f"{sent:%d %b %Y, %I:%M %p}" if sent else "-"})
    st.dataframe(pd.DataFrame(rows), hide_index=True, width="stretch")
