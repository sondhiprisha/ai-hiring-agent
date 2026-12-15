"""LangChain + LangGraph tests. Offline: temp SQLite DB, temp checkpoint file, dry-run
email into a temp folder, and a fake chat model. No API key, server or SMTP needed."""
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest  # noqa: E402
from fpdf import FPDF  # noqa: E402

from core import config, db, llm, workflow  # noqa: E402
from core.schemas import ResumeScore  # noqa: E402

JD = ("Senior Python developer. Must have Python, Django, PostgreSQL, Docker, AWS, Redis, "
      "Git and unit testing. 4+ years.")


def _pdf(name: str, skills: str, years: int) -> bytes:
    d = FPDF()
    d.add_page()
    d.set_font("Helvetica", size=11)
    d.multi_cell(0, 6, f"{name}\nEmail: {name.split()[0].lower()}@example.com | +91 9876543210\n\n"
                       f"Backend developer with {years} years of experience.\nSkills: {skills}\n"
                       f"Built APIs and services for payments and logistics platforms.")
    return bytes(d.output())


@pytest.fixture()
def env(tmp_path, monkeypatch):
    """Point every file the app writes at a temp folder, and force offline mode."""
    monkeypatch.setattr(config, "DB_BACKEND", "sqlite")
    monkeypatch.setattr(config, "SQLITE_PATH", tmp_path / "test.db")
    monkeypatch.setattr(config, "CHECKPOINT_PATH", tmp_path / "workflows.db")
    for attr in ("UPLOAD_DIR", "OFFER_DIR", "OUTBOX_DIR"):
        (tmp_path / attr).mkdir()
        monkeypatch.setattr(config, attr, tmp_path / attr)
    monkeypatch.setattr(config, "OFFLINE_MODE", True)
    monkeypatch.setattr(config, "EMAIL_DRY_RUN", True)
    monkeypatch.setattr(db, "_sqlite_ready", False)
    monkeypatch.setattr(workflow, "_graph", None)
    monkeypatch.setattr(workflow, "_saver", None)
    return tmp_path


def _screen(n_top=1):
    from core import pipeline

    job_id = db.create_job("Backend Dev", JD, n_top)
    files = [("strong.pdf", _pdf("Asha Rao", "Python, Django, PostgreSQL, Docker, AWS, Redis, Git", 6)),
             ("weak.pdf", _pdf("Ben Das", "Excel, Tableau", 1))]
    files += [files[0], ("broken.pdf", b"not a pdf")]  # duplicate + unreadable
    ticks = []
    result = pipeline.process_resumes(job_id, files, lambda d, t, n: ticks.append(d))
    return job_id, result, ticks


def test_screening_graph_scores_ranks_and_handles_bad_files(env):
    job_id, result, ticks = _screen(n_top=1)
    assert result["scored"] == 2
    assert result["skipped"] == ["strong.pdf"]
    assert [f for f, _ in result["failed"]] == ["broken.pdf"]
    assert ticks == [1, 2, 3]  # one progress event per analysed file
    cands = db.list_candidates(job_id)
    assert cands[0]["name"] == "Asha Rao" and cands[0]["status"] == "shortlisted"
    assert cands[1]["status"] == "scored"


def test_hiring_graph_full_flow_with_loops(env):
    job_id, _, _ = _screen()
    cid = db.list_candidates(job_id)[0]["id"]
    status = lambda: db.get_candidate(cid)["status"]  # noqa: E731

    assert workflow.current_step(cid) == "hr_review"
    workflow.hr_decision(cid, "approved", "good fit")
    assert status() == "approved" and workflow.current_step(cid) == "schedule_interview"
    with pytest.raises(workflow.WorkflowError):  # double click must not approve twice
        workflow.hr_decision(cid, "approved")

    workflow.schedule(cid, datetime.now() + timedelta(days=1), 45, "Online", "meet/x", "Ravi", True)
    assert status() == "interview_scheduled"
    assert db.get_latest_interview(cid)["questions"]  # generated automatically by the graph
    assert workflow.current_step(cid) == "interview_outcome"
    workflow.regenerate_questions(cid)  # loop back to generate_questions
    assert workflow.current_step(cid) == "interview_outcome"

    workflow.interview_outcome(cid, "selected")
    assert workflow.current_step(cid) == "prepare_offer"
    details = dict(position="Backend Dev", annual_ctc="INR 20,00,000", joining_date=date(2027, 2, 1),
                   accept_by=date(2027, 1, 10), reporting_to="CTO", work_location="Remote")
    workflow.prepare_offer(cid, **details)
    assert workflow.current_step(cid) == "send_offer"
    workflow.prepare_offer(cid, **{**details, "annual_ctc": "INR 22,00,000"})  # revise loop
    assert db.get_offer(cid)["annual_ctc"] == "INR 22,00,000"

    workflow.send_offer(cid)
    assert status() == "offered" and workflow.current_step(cid) is None
    assert len(list(config.OUTBOX_DIR.glob("*.eml"))) == 2  # invite + offer (dry run)
    assert len(workflow.history(cid)) >= 8


def test_reject_and_undo_restarts_workflow(env):
    job_id, _, _ = _screen()
    cid = db.list_candidates(job_id)[0]["id"]
    workflow.hr_decision(cid, "rejected")
    assert workflow.current_step(cid) is None
    workflow.reset(cid, "shortlisted")
    assert workflow.current_step(cid) == "hr_review"


def test_workflow_joins_at_db_status_for_existing_candidates(env):
    job_id, _, _ = _screen()
    cid = db.list_candidates(job_id)[0]["id"]
    db.update_candidate_status(cid, "approved")  # e.g. decided before LangGraph existed
    assert workflow.current_step(cid) == "schedule_interview"


def test_structured_chain_parses_fenced_json_from_fake_model(monkeypatch):
    from langchain_core.language_models.fake_chat_models import FakeListChatModel

    fake = FakeListChatModel(responses=['```json\n{"score": 72, "summary": "Solid.", '
                                        '"matched_skills": ["Python"]}\n```'])
    monkeypatch.setattr(config, "OFFLINE_MODE", False)
    monkeypatch.setattr(llm, "get_chat_model", lambda temperature=0.0: fake)
    monkeypatch.setattr(llm, "_chains", {})
    out = llm.structured_chain("Score the resume.", ResumeScore).invoke({"input": "resume"})
    assert isinstance(out, ResumeScore)
    assert out.score == 72 and out.matched_skills == ["Python"]
