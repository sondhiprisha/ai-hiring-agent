"""
Whiteboard step 3: Score each resume (LLM via LangChain: Claude or DeepSeek).

The model gets the JD + one resume and must return strict JSON with a 0-100
score and its reasons. HR sees the reasons, not just a number: an unexplained
AI score is not something HR should approve/reject on.
"""
import re

from core import config, extractor, llm
from core.schemas import ResumeScore

SYSTEM_PROMPT = """You are an expert technical recruiter screening resumes against a job description.
Score fairly and consistently using ONLY job-relevant evidence in the resume.
Ignore name, gender, age, religion, caste, marital status, photo, nationality and college prestige.

Scoring rubric (total 100):
- Required skills match: 40
- Relevant experience (years and depth): 30
- Projects / achievements relevant to the role: 20
- Education / certifications relevant to the role: 10

Return ONLY a JSON object with exactly these keys:
{
  "name": string or null,
  "email": string or null,
  "phone": string or null,
  "score": number (0-100),
  "experience_years": number or null,
  "matched_skills": [string],
  "missing_skills": [string],
  "summary": string (2-3 sentences explaining the score)
}"""


def score_resume(jd_text: str, resume_text: str) -> dict:
    resume_text = resume_text[: config.MAX_RESUME_CHARS]
    if config.OFFLINE_MODE:
        result = offline_score(jd_text, resume_text)
    else:
        user = f"JOB DESCRIPTION:\n{jd_text}\n\n---\nRESUME:\n{resume_text}"
        chain = llm.structured_chain(SYSTEM_PROMPT, ResumeScore)  # LangChain runnable
        result = chain.invoke({"input": user}).model_dump()
    return normalise(result, resume_text)


def normalise(result: dict, resume_text: str) -> dict:
    """Never trust model output blindly: clamp, type-check, fill gaps."""
    try:
        score = float(result.get("score", 0))
    except (TypeError, ValueError):
        score = 0.0
    exp = result.get("experience_years")
    try:
        exp = float(exp) if exp is not None else None
    except (TypeError, ValueError):
        exp = None
    return {
        "name": result.get("name") or extractor.guess_name(resume_text) or "Unknown",
        "email": result.get("email") or extractor.find_email(resume_text),
        "phone": result.get("phone") or extractor.find_phone(resume_text),
        "score": round(max(0.0, min(100.0, score)), 2),
        "experience_years": exp,
        "matched_skills": [str(s) for s in (result.get("matched_skills") or [])][:30],
        "missing_skills": [str(s) for s in (result.get("missing_skills") or [])][:30],
        "summary": str(result.get("summary") or "")[:2000],
    }


# ----------------------------------------------------------------------------
# OFFLINE fallback: crude keyword overlap. Good enough to build and test the
# pipeline without an API key. NOT good enough to hire with.
# ----------------------------------------------------------------------------
SKILL_VOCAB = [
    "python", "java", "javascript", "typescript", "c++", "c#", "go", "sql", "mysql",
    "postgresql", "mongodb", "redis", "django", "flask", "fastapi", "streamlit", "react",
    "node.js", "html", "css", "rest api", "graphql", "docker", "kubernetes", "aws", "azure",
    "gcp", "git", "linux", "pandas", "numpy", "scikit-learn", "tensorflow", "pytorch",
    "machine learning", "deep learning", "nlp", "llm", "langchain", "data analysis",
    "power bi", "tableau", "excel", "spark", "airflow", "ci/cd", "unit testing", "agile",
]


def _skills_in(text: str) -> set[str]:
    t = text.lower()
    found = set()
    for s in SKILL_VOCAB:
        if re.search(r"(?<![a-z0-9])" + re.escape(s) + r"(?![a-z0-9])", t):
            found.add(s)
    return found


def offline_score(jd_text: str, resume_text: str) -> dict:
    jd_skills = _skills_in(jd_text)
    cv_skills = _skills_in(resume_text)
    matched = sorted(jd_skills & cv_skills)
    missing = sorted(jd_skills - cv_skills)
    skill_part = (len(matched) / len(jd_skills) * 70) if jd_skills else 35
    years = re.findall(r"(\d{1,2})\+?\s*(?:years|yrs)", resume_text.lower())
    exp = max((int(y) for y in years), default=0)
    exp_part = min(exp, 6) / 6 * 30
    return {
        "score": skill_part + exp_part,
        "experience_years": exp or None,
        "matched_skills": matched,
        "missing_skills": missing,
        "summary": f"[OFFLINE keyword score] Matched {len(matched)}/{len(jd_skills)} JD skills; "
                   f"~{exp} years experience mentioned.",
    }
