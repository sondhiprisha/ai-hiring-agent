"""Steps 1-4: HR uploads JD + resumes -> extract -> score -> rank & shortlist."""
import pandas as pd
import streamlit as st

from core import config, db, extractor, pipeline, ui

ui.setup_page("Upload & Score", "📄")
ui.page_header("Upload & Score",
               "Add a job description, upload resumes, and let AI score, rank and shortlist them.",
               step=1)
if not ui.db_ok():
    st.stop()

# ---------------- Step A: the job opening (JD) ----------------
has_jobs = bool(db.list_jobs())
ui.section("1. Job opening", subtitle="Resumes are scored against this job description.")
with st.expander("Create a new job opening", expanded=not has_jobs, icon=":material/add_circle:"):
    with st.form("new_job", clear_on_submit=True):
        title = st.text_input("Job title", placeholder="e.g. Python Developer")
        jd_text = st.text_area("Paste the job description", height=200)
        jd_file = st.file_uploader("...or upload the JD (PDF/TXT)", type=["pdf", "txt"])
        top_n = st.number_input("Shortlist top N", min_value=1, max_value=100,
                                value=config.DEFAULT_TOP_N)
        if st.form_submit_button("Create job", type="primary", icon=":material/add:"):
            if jd_file is not None:
                try:
                    jd_text = extractor.extract_text(jd_file.name, jd_file.getvalue())
                except extractor.ExtractionError as exc:
                    st.error(f"JD file: {exc}")
                    st.stop()
            if not title.strip() or len(jd_text.strip()) < 50:
                st.error("Give a title and a real JD (at least 50 characters).")
            else:
                st.session_state["job_id"] = db.create_job(title.strip(), jd_text.strip(), int(top_n))
                st.toast("Job created. Now upload resumes below.", icon=":material/check_circle:")
                st.rerun()

job = ui.job_selector()
if job:
    counts = db.pipeline_counts(job["id"])
    with ui.card("job"):
        ui.job_card(job, sum(counts.values()), counts.get("shortlisted", 0))
        with st.expander("Full job description", icon=":material/description:"):
            st.text(job["description"])
    st.caption("Switch between job openings from the sidebar.")

# ---------------- Step B: upload resumes ----------------
ui.section("2. Upload resumes",
           subtitle="Drop in PDF resumes: 1 or 100+ at once. Each one is read, scored and ranked.")
if not job:
    ui.empty_state("Create a job opening above first. Resumes are scored against its job "
                   "description.")
    st.stop()

def _set_top_n(job_id: int, key: str):
    """Save the new shortlist size and re-rank right away (HR decisions are kept)."""
    n = int(st.session_state[key])
    db.update_job_top_n(job_id, n)
    pipeline.rerank(job_id)
    st.toast(f"Shortlist set to top {n}. Ranking updated.", icon=":material/check_circle:")


# A fresh key after each batch clears the uploader, so the same files aren't resubmitted.
batch = st.session_state.setdefault("upload_batch", 0)
up_col, n_col = st.columns([3, 1])
with up_col:
    files = st.file_uploader(
        f"Resumes for {job['title']} (PDF)",
        type=["pdf"], accept_multiple_files=True, key=f"resumes_{job['id']}_{batch}")
with n_col:
    top_n_key = f"top_n_{job['id']}"
    st.number_input(
        "Shortlist top N", min_value=1, max_value=500, value=int(job["top_n"]), step=1,
        key=top_n_key, on_change=_set_top_n, args=(job["id"], top_n_key),
        help="How many of the highest-scoring candidates are marked Shortlisted for HR review. "
             "Changing it re-ranks existing candidates straight away; candidates HR has "
             "already approved or rejected keep their status.")
if files:
    size_mb = sum(f.size for f in files) / 1_048_576
    st.caption(f"**{len(files)}** resume(s) selected · {size_mb:.1f} MB · "
               f"the top **{job['top_n']}** will be shortlisted")

if st.button(f"Extract, score and rank {len(files) if files else ''} resume(s)".replace("  ", " "),
             type="primary", disabled=not files, icon=":material/auto_awesome:"):
    bar = st.progress(0.0, text="Starting...")

    def progress(done, total, name):
        bar.progress(done / total, text=f"Processed {done}/{total}: {name}")

    result = pipeline.process_resumes(job["id"], [(f.name, f.getvalue()) for f in files], progress)
    bar.empty()
    st.session_state["upload_batch"] = batch + 1
    st.session_state["last_upload_result"] = result
    st.rerun()

# Report of the last batch (shown after the rerun that cleared the uploader)
result = st.session_state.pop("last_upload_result", None)
if result:
    st.success(f"Scored {result['scored']} resume(s) and updated the ranking.")
    if result["skipped"]:
        st.info(f"Skipped {len(result['skipped'])} file(s) already uploaded for this job: "
                + ", ".join(result["skipped"][:10]) + (" ..." if len(result["skipped"]) > 10 else ""))
    if result["failed"]:
        with st.expander(f"{len(result['failed'])} file(s) had problems", icon=":material/warning:"):
            for name, err in result["failed"]:
                st.markdown(f"- **{name}**: {err}")

# ---------------- Ranking ----------------
cands = db.list_candidates(job["id"])
if not cands:
    ui.empty_state("No resumes uploaded for this job yet. Upload some PDFs above to get started.")
    st.stop()

ui.section("3. Ranking", len(cands), subtitle="Everyone scored for this job, best first. "
           "The top N are shortlisted for HR review.")
c1, c2, _ = st.columns([1, 1.4, 3])
if c1.button("Re-rank", icon=":material/sort:"):
    pipeline.rerank(job["id"])
    st.rerun()
if any(c["status"] == "score_failed" for c in cands) and c2.button("Retry failed scoring",
                                                                   icon=":material/refresh:"):
    n = pipeline.retry_failed_scoring(job["id"])
    st.success(f"Re-scored {n} candidate(s).")
    st.rerun()

df = pd.DataFrame([{
    "Rank": c.get("rank_position"),
    "Name": c.get("name"),
    "Score": None if c.get("score") is None else float(c["score"]),
    "Exp (yrs)": c.get("experience_years"),
    "Status": ui.STATUS_LABEL.get(c["status"], c["status"]),
    "Email": c.get("email"),
    "File": c["file_name"],
} for c in cands])
st.dataframe(
    df, hide_index=True, width="stretch",
    column_config={
        "Rank": st.column_config.NumberColumn("Rank", format="#%d", width="small"),
        "Score": st.column_config.ProgressColumn("Score", min_value=0, max_value=100, format="%.0f"),
        "Exp (yrs)": st.column_config.NumberColumn("Experience", format="%.1f yrs"),
        "Email": st.column_config.TextColumn("Email"),
    },
)

st.caption(f"The top {job['top_n']} candidates are marked Shortlisted. "
           "Go to **HR Review** to approve or reject them.")
ui.section("Candidate profiles", subtitle="Score, reasons and skills for each candidate.")
PAGE = 20
pages = max(1, -(-len(cands) // PAGE))
page = 1
if pages > 1:
    page = st.segmented_control(
        "Page", list(range(1, pages + 1)), default=1, key=f"prof_page_{job['id']}",
        format_func=lambda n: f"{(n - 1) * PAGE + 1}-{min(n * PAGE, len(cands))}") or 1
for c in cands[(page - 1) * PAGE: page * PAGE]:
    with ui.card(f"rank_{c['id']}"):
        ui.candidate_card(c)
