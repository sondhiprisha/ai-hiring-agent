"""Steps 6-7: Schedule interviews, then generate interview questions (DeepSeek)."""
from datetime import date, datetime, time, timedelta

import streamlit as st

from core import db, questions, scheduler, ui

ui.setup_page("Interviews", "📅")
ui.page_header("Interviews",
               "Schedule interviews, generate tailored questions, and record the outcome.",
               step="Step 3 of 4")
if not ui.db_ok():
    st.stop()
job = ui.job_selector()
if not job:
    st.stop()

# ---------------- Step 6: schedule approved candidates ----------------
approved = db.list_candidates(job["id"], ["approved"])
ui.section("Approved, not yet scheduled", len(approved))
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
                    try:
                        _, msg = scheduler.schedule_interview(
                            c, job, datetime.combine(d, t), int(dur), mode, loc, interviewer,
                            send_invite=send and bool(c.get("email")))
                        st.success(msg)
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Scheduling failed: {exc}")

# ---------------- Step 7: questions + outcome ----------------
scheduled = db.list_candidates(job["id"], ["interview_scheduled"])
ui.section("Scheduled", len(scheduled))
if not scheduled:
    ui.empty_state("No interviews scheduled yet.")
for c in scheduled:
    iv = db.get_latest_interview(c["id"])
    with ui.card(f"iv_{c['id']}"):
        ui.candidate_card(c)
        if iv:
            m1, m2, m3, m4 = st.columns(4)
            m1.markdown(f"**:material/event: When**  \n{iv['scheduled_at']:%a %d %b %Y, %I:%M %p}")
            m2.markdown(f"**:material/schedule: Duration**  \n{iv['duration_min']} min · {iv['mode']}")
            m3.markdown(f"**:material/person: Interviewer**  \n{iv['interviewer'] or '-'}")
            m4.markdown(f"**:material/mail: Invite**  \n{'Sent' if iv['invite_sent'] else 'Not sent'}")
            if iv.get("location"):
                st.caption(f"Where / link: {iv['location']}")
            qs = iv.get("questions") or []
            label = "Regenerate questions" if qs else "Generate interview questions"
            if st.button(label, key=f"q_{c['id']}", icon=":material/auto_awesome:"):
                with st.spinner("Generating questions..."):
                    try:
                        qs = questions.generate_questions(job["description"], c)
                        db.update_interview_questions(iv["id"], qs)
                        st.rerun()
                    except Exception as exc:
                        st.error(f"Question generation failed: {exc}")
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
        st.divider()
        note = st.text_input("Interview feedback", key=f"fb_{c['id']}")
        s, n, _ = st.columns([1, 1, 4])
        if s.button("Selected", key=f"sel_{c['id']}", type="primary", icon=":material/emoji_events:",
                    width="stretch"):
            db.update_candidate_status(c["id"], "selected", note or None)
            st.rerun()
        if n.button("Not selected", key=f"ns_{c['id']}", icon=":material/close:", width="stretch"):
            db.update_candidate_status(c["id"], "not_selected", note or None)
            st.rerun()
