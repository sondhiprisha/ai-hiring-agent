"""
Whiteboard step 7: Generate interview questions (LLM via LangChain).

Questions are tailored to THIS candidate: they probe the JD skills the
candidate claims (to verify) and the ones they are missing (to check gaps).
"""
from core import config, llm
from core.schemas import QuestionSet

SYSTEM_PROMPT = """You are a senior interviewer. Write interview questions for one candidate.
Return ONLY JSON: {"questions": [{"category": string, "question": string, "what_to_look_for": string}]}
Produce exactly 10 questions:
- 4 technical questions that VERIFY skills the candidate claims and the JD needs
- 2 questions that probe the candidate's MISSING skills / gaps
- 2 questions about a specific project or experience from their resume
- 2 behavioural questions relevant to the role
Keep each question under 40 words. No questions about personal life, age, religion or family."""


def generate_questions(jd_text: str, candidate: dict) -> list[dict]:
    if config.OFFLINE_MODE:
        return offline_questions(candidate)
    user = (
        f"JOB DESCRIPTION:\n{jd_text}\n\n---\nCANDIDATE: {candidate.get('name')}\n"
        f"Matched skills: {', '.join(candidate.get('matched_skills') or [])}\n"
        f"Missing skills: {', '.join(candidate.get('missing_skills') or [])}\n"
        f"Screening summary: {candidate.get('summary')}\n\n"
        f"RESUME:\n{(candidate.get('resume_text') or '')[: config.MAX_RESUME_CHARS]}"
    )
    chain = llm.structured_chain(SYSTEM_PROMPT, QuestionSet, temperature=0.4)
    result: QuestionSet = chain.invoke({"input": user})
    return [
        {"category": q.category or "General",
         "question": q.question.strip(),
         "what_to_look_for": q.what_to_look_for.strip()}
        for q in result.questions if q.question.strip()
    ]


def offline_questions(candidate: dict) -> list[dict]:
    qs = []
    for s in (candidate.get("matched_skills") or [])[:4]:
        qs.append({"category": "Technical (verify)",
                   "question": f"Walk me through a real problem you solved using {s}. "
                               f"What would you do differently today?",
                   "what_to_look_for": f"Concrete detail that proves hands-on {s} use."})
    for s in (candidate.get("missing_skills") or [])[:2]:
        qs.append({"category": "Gap check",
                   "question": f"The role needs {s}. What exposure do you have, and how would you ramp up?",
                   "what_to_look_for": "Honesty about the gap and a realistic learning plan."})
    qs += [
        {"category": "Project", "question": "Pick the project on your resume you are proudest of. "
                                            "What was your exact contribution?",
         "what_to_look_for": "Clear ownership, not just team achievements."},
        {"category": "Behavioural", "question": "Tell me about a time you disagreed with a teammate "
                                                "on a technical decision. What happened?",
         "what_to_look_for": "Respectful conflict handling, outcome focus."},
    ]
    return qs
