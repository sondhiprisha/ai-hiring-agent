"""
Pydantic schemas for everything the LLM must return.

LangChain's `with_structured_output(...)` turns these into the provider's native
structured-output format (Claude: JSON schema; DeepSeek: JSON mode) and parses the
reply back into these objects, so the rest of the app never parses raw JSON.

Ranges (score 0-100 etc.) are enforced afterwards in scorer.normalise(): providers'
schema support for numeric limits varies, and we clamp anyway.
"""
from pydantic import BaseModel, Field


class ResumeScore(BaseModel):
    """Screening result for one resume against one job description."""
    name: str | None = Field(None, description="Candidate's full name")
    email: str | None = Field(None, description="Candidate's email address")
    phone: str | None = Field(None, description="Candidate's phone number")
    score: float = Field(description="Overall fit score from 0 to 100, using the rubric")
    experience_years: float | None = Field(None, description="Total relevant years of experience")
    matched_skills: list[str] = Field(default_factory=list,
                                      description="Job-description skills the resume shows")
    missing_skills: list[str] = Field(default_factory=list,
                                      description="Job-description skills the resume lacks")
    summary: str = Field(description="2-3 sentences explaining the score")


class InterviewQuestion(BaseModel):
    category: str = Field(description="e.g. Technical (verify), Gap check, Project, Behavioural")
    question: str = Field(description="The question, under 40 words")
    what_to_look_for: str = Field(description="What a strong answer contains")


class QuestionSet(BaseModel):
    """Tailored interview questions for one candidate."""
    questions: list[InterviewQuestion]
