"""Step 8: Generate offer letter (PDF) and send it (SMTP)."""
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import streamlit as st

from core import config, db, mailer, offer_letter, ui

ui.setup_page("Offer Letters", "✉️")
ui.page_header("Offer Letters",
               "Generate a PDF offer letter for each selected candidate, review it, and send it.",
               step="Step 4 of 4")
if not ui.db_ok():
    st.stop()
job = ui.job_selector()
if not job:
    st.stop()

selected = db.list_candidates(job["id"], ["selected"])
ui.section("Selected after interview", len(selected))
if not selected:
    ui.empty_state("No selected candidates yet. Mark candidates as Selected on the Interviews page.")

for c in selected:
    with ui.card(f"offer_{c['id']}"):
        ui.candidate_card(c)
        with st.form(f"offer_{c['id']}"):
            col1, col2 = st.columns(2)
            position = col1.text_input("Position", value=job["title"])
            ctc = col2.text_input("Annual CTC", placeholder="e.g. INR 8,00,000")
            joining = col1.date_input("Joining date", value=date.today() + timedelta(days=30))
            accept_by = col2.date_input("Accept by", value=date.today() + timedelta(days=7))
            reporting = col1.text_input("Reports to", value="Engineering Manager")
            location = col2.text_input("Work location", value=config.COMPANY_ADDRESS)
            if st.form_submit_button("Generate offer letter PDF", type="primary",
                                     icon=":material/picture_as_pdf:"):
                if not ctc.strip():
                    st.error("Enter the CTC. The letter never guesses salary.")
                else:
                    path = offer_letter.generate_offer_pdf(c, position, ctc, joining, reporting,
                                                           location, accept_by)
                    db.create_offer(c["id"], position, ctc, joining, path)
                    st.session_state[f"accept_by_{c['id']}"] = accept_by
                    st.success(f"Generated {path.name}. Review it, then send.")

        offer = db.get_offer(c["id"])
        if offer and offer.get("pdf_path") and Path(offer["pdf_path"]).exists():
            pdf_bytes = Path(offer["pdf_path"]).read_bytes()
            st.download_button("Download / review PDF", pdf_bytes, icon=":material/download:",
                               file_name=Path(offer["pdf_path"]).name, mime="application/pdf",
                               key=f"dl_{c['id']}")
            if not c.get("email"):
                st.error("No email on file for this candidate.")
            elif st.button(f"Send offer to {c['email']}", key=f"send_{c['id']}", type="primary",
                           icon=":material/send:"):
                accept_by = st.session_state.get(f"accept_by_{c['id']}",
                                                 date.today() + timedelta(days=7))
                try:
                    msg = mailer.send_email(
                        c["email"], f"Offer of employment - {offer['position']} | {config.COMPANY_NAME}",
                        offer_letter.offer_email_body(c["name"], offer["position"], accept_by),
                        [(Path(offer["pdf_path"]).name, pdf_bytes, "application/pdf")])
                    db.mark_offer_sent(offer["id"], c["id"])
                    st.success(msg)
                    st.rerun()
                except Exception as exc:
                    st.error(f"Sending failed: {exc}")

offered = db.list_candidates(job["id"], ["offered"])
ui.section("Offers sent", len(offered))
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
