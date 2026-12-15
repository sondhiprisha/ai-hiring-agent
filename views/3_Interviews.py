"""Steps 6-7: schedule interviews, AI interview questions, outcome.
Every action resumes the candidate's LangGraph workflow (core/workflow.py)."""
from datetime import date, datetime, time, timedelta

import streamlit as st

from core import db, ui, workflow

ui.setup_page("Interviews", "📅")
ui.page_header("Interviews",
               "Schedule interviews, generate tailored questions, and record the outcome.",
               step=3)
if not ui.db_ok():
    st.stop()
job = ui.job_selector()
if not job:
    st.stop()

# ---------------- Step 6: schedule approved candidates ----------------
approved = db.list_candidates(job["id"], ["approved"])
ui.section("Approved, not yet scheduled", len(approved), subtitle="Pick a slot; the invite goes out with a calendar file and questions are generated automatically.")
if not approved:
    ui.empty_state("No one is waiting to be scheduled. Approve candidates on the HR Review page first.")
for c in approved:
    with ui.card(f"sched_{c['id']}"):
        ui.candidate_card(c)
        if not c.get("email"):
            st.error("No email found in this resume, so the invite can't be sent.")
        with st.form(f"sched_{c['id']}"):
            col1, col2, col3 = st.columns(3)
            d = col1.date_input("Date", value=date.today() + timedelta(days=2), min_value=date.today())
            t = col2.time_input("Time", value=time(11, 0), step=900)
            dur = col3.number_input("Duration (min)", 15, 240, 45, step=15)
            mode = col1.selectbox("Mode", ["Online", "In person", "Phone"])
            loc = col2.text_input("Meeting link / address")
            interviewer = col3.text_input("Interviewer")
            send = st.checkbox("Email invite with calendar file", value=bool(c.get("email")))
            if st.form_submit_button("Schedule interview", type="primary",
                                     icon=":material/event:"):
                if not loc or not interviewer:
                    st.error("Fill in the link/address and the interviewer.")
                else:
                    # resumes the workflow at schedule_interview; the graph then
                    # generates tailored interview questions automatically
                    ui.run_step(workflow.schedule, c["id"], datetime.combine(d, t), int(dur),
                                mode, loc, interviewer, send and bool(c.get("email")))

# ---------------- Step 7: questions + outcome ----------------
scheduled = db.list_candidates(job["id"], ["interview_scheduled"])
ui.section("Scheduled", len(scheduled), subtitle="Review the AI questions, then record the interview outcome.")
if not scheduled:
    ui.empty_state("No interviews scheduled yet.")
for c in scheduled:
    iv = db.get_latest_interview(c["id"])
    with ui.card(f"iv_{c['id']}"):
        ui.candidate_card(c)
        if iv:
            ui.info_tiles([
                ("calendar", "When", f"{iv['scheduled_at']:%a %d %b, %I:%M %p}"),
                ("clock", "Duration", f"{iv['duration_min']} min · {iv['mode']}"),
                ("user", "Interviewer", iv["interviewer"] or "-"),
                ("mail", "Invite", "Emailed" if iv["invite_sent"] else "Not sent"),
                ("link", "Where / link", iv["location"] or "-"),
            ])
            qs = iv.get("questions") or []
            label = "Regenerate questions" if qs else "Generate interview questions"
            if st.button(label, key=f"q_{c['id']}", icon=":material/auto_awesome:"):
                # loops the graph back from interview_outcome to generate_questions
                ui.run_step(workflow.regenerate_questions, c["id"])
            if qs:
                with st.expander(f"Interview questions ({len(qs)})", expanded=True,
                                 icon=":material/quiz:"):
                    for i, q in enumerate(qs, 1):
                        st.markdown(f"**{i}. [{q['category']}]** {q['question']}")
                        if q.get("what_to_look_for"):
                            st.caption(f"Look for: {q['what_to_look_for']}")
                    txt = "\n\n".join(f"{i}. [{q['category']}] {q['question']}\n   Look for: "
                                      f"{q.get('what_to_look_for', '')}" for i, q in enumerate(qs, 1))
                    st.download_button("Download questions (.txt)", txt, icon=":material/download:",
                                       file_name=f"questions_{c['id']}.txt", key=f"dl_{c['id']}")
        ui.workflow_history(c["id"])
        st.divider()
        note = st.text_input("Interview feedback", key=f"fb_{c['id']}")
        s, n, _ = st.columns([1, 1, 4])
        if s.button("Selected", key=f"sel_{c['id']}", type="primary", icon=":material/emoji_events:",
                    width="stretch"):
            ui.run_step(workflow.interview_outcome, c["id"], "selected", note or None)
        if n.button("Not selected", key=f"ns_{c['id']}", icon=":material/close:", width="stretch"):
            ui.run_step(workflow.interview_outcome, c["id"], "not_selected", note or None)
