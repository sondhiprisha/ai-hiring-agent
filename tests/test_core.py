"""Unit tests that need no database, no API key and no SMTP.  Run:  pytest -q"""
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest  # noqa: E402

from core import extractor, llm, ranker, scheduler, scorer  # noqa: E402


def test_parse_json_with_fences():
    assert llm.parse_json('```json\n{"score": 80}\n```') == {"score": 80}
    assert llm.parse_json('Sure! {"score": 5} hope this helps') == {"score": 5}


def test_normalise_clamps_bad_model_output():
    r = scorer.normalise({"score": "250", "matched_skills": None}, "Asha Rao\nasha@x.com")
    assert r["score"] == 100.0
    assert r["matched_skills"] == []
    assert r["email"] == "asha@x.com"
    assert scorer.normalise({"score": "abc"}, "")["score"] == 0.0


def test_offline_score_prefers_matching_resume():
    jd = "Need Python, Django, MySQL, Docker and AWS. 3+ years."
    good = scorer.offline_score(jd, "5 years Python Django MySQL Docker AWS developer")
    bad = scorer.offline_score(jd, "1 years Excel and Tableau analyst")
    assert good["score"] > bad["score"]
    assert "python" in good["matched_skills"]


def test_rank_top_n_and_locked_status():
    cands = [
        {"id": 1, "score": 50, "experience_years": 2, "status": "scored"},
        {"id": 2, "score": 90, "experience_years": 1, "status": "scored"},
        {"id": 3, "score": 90, "experience_years": 4, "status": "rejected"},
        {"id": 4, "score": 70, "experience_years": 0, "status": "scored"},
        {"id": 5, "score": None, "status": "extraction_failed"},
    ]
    out = {r["id"]: r for r in ranker.rank_candidates(cands, top_n=3)}
    assert out[3]["rank_position"] == 1 and out[3]["status"] == "rejected"  # HR decision kept
    assert out[2]["rank_position"] == 2 and out[2]["status"] == "shortlisted"
    assert out[4]["status"] == "shortlisted"
    assert out[1]["status"] == "scored"
    assert 5 not in out


def test_extractor_rejects_unsupported_and_empty():
    with pytest.raises(extractor.ExtractionError):
        extractor.extract_text("cv.docx", b"x")
    with pytest.raises(extractor.ExtractionError):
        extractor.extract_text_from_pdf(b"not a pdf")


def test_contact_helpers():
    t = "Ravi Kumar\nravi.k@mail.com | +91 98765 43210"
    assert extractor.find_email(t) == "ravi.k@mail.com"
    assert extractor.guess_name(t) == "Ravi Kumar"
    assert "98765" in extractor.find_phone(t)


def test_ics_converts_ist_to_utc():
    ics = scheduler.build_ics("Interview", datetime(2026, 12, 20, 11, 0), 45, "Meet, link",
                              "desc", "hr@x.com", "c@x.com").decode()
    assert "DTSTART:20261220T053000Z" in ics   # 11:00 IST = 05:30 UTC
    assert "DTEND:20261220T061500Z" in ics
    assert "LOCATION:Meet\\, link" in ics
