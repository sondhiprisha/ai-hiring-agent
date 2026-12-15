"""
Screening graph (whiteboard steps 1-4), one run per upload batch.

    START -> prepare --(Send: one task per new resume)--> analyse_resume --> rank -> END
                   \\-------------(nothing new to score)--------------------/

- prepare: drop files already in this job or repeated in the batch, save originals.
- analyse_resume: extract text (pdfplumber) + score (LangChain LLM or offline),
  save the candidate immediately. Runs in parallel (max_concurrency =
  SCORING_WORKERS) because each resume mostly waits on the AI API.
  Emits a progress event through LangGraph's custom stream.
- rank: rank everyone in the job and shortlist the top N.

No checkpointer: a batch runs start-to-finish in one call, and every candidate is
already saved to the database by analyse_resume, so nothing is lost on failure.
"""
import operator
from pathlib import Path
from typing import Annotated, TypedDict

from langgraph.config import get_stream_writer
from langgraph.graph import END, START, StateGraph
from langgraph.types import Send

from core import config, db, extractor, ranker, scorer


class ResumeFile(TypedDict):
    name: str
    data: bytes


class ScreeningState(TypedDict, total=False):
    job_id: int
    files: list[ResumeFile]                         # input
    jd_text: str
    todo: list[ResumeFile]
    skipped: list[str]
    results: Annotated[list[dict], operator.add]    # one entry per analysed resume
    total: int


class ResumeTask(TypedDict):
    job_id: int
    jd_text: str
    file: ResumeFile


def prepare(state: ScreeningState) -> dict:
    job = db.get_job(state["job_id"])
    if not job:
        raise ValueError(f"Job {state['job_id']} not found")
    seen = {c["file_name"] for c in db.list_candidates(job["id"])}
    todo, skipped = [], []
    for f in state["files"]:
        if f["name"] in seen:  # clicking twice / selecting a file twice must not duplicate
            skipped.append(f["name"])
            continue
        seen.add(f["name"])
        (Path(config.UPLOAD_DIR) / f"job{job['id']}_{Path(f['name']).name}").write_bytes(f["data"])
        todo.append(f)
    return {"jd_text": job["description"], "todo": todo, "skipped": skipped, "total": len(todo)}


def dispatch(state: ScreeningState):
    """Fan out: one analyse_resume task per new file (LangGraph Send API)."""
    if not state["todo"]:
        return "rank"
    return [Send("analyse_resume", {"job_id": state["job_id"], "jd_text": state["jd_text"],
                                    "file": f}) for f in state["todo"]]


def analyse_resume(task: ResumeTask) -> dict:
    name, data = task["file"]["name"], task["file"]["data"]
    try:
        text = extractor.extract_text(name, data)
    except extractor.ExtractionError as exc:
        status, text, err = "extraction_failed", "", str(exc)
        result = {"summary": err, "name": Path(name).stem}
    else:
        try:
            result, status, err = scorer.score_resume(task["jd_text"], text), "scored", None
        except Exception as exc:  # API down, bad key, rate limit...
            status, err = "score_failed", f"Scoring failed: {exc}"
            result = {"summary": err, "name": extractor.guess_name(text) or Path(name).stem,
                      "email": extractor.find_email(text)}
    # saved immediately, so one failure never loses the rest of the batch
    db.insert_candidate(task["job_id"], name, text, result, status=status)
    get_stream_writer()({"file": name, "status": status})
    return {"results": [{"file": name, "status": status, "error": err}]}


def rank(state: ScreeningState) -> dict:
    job = db.get_job(state["job_id"])
    ranked = ranker.rank_candidates(db.list_candidates(job["id"]), job["top_n"])
    if ranked:
        db.save_ranking(ranked)
    return {}


def build_screening_graph():
    g = StateGraph(ScreeningState)
    g.add_node("prepare", prepare)
    g.add_node("analyse_resume", analyse_resume)
    g.add_node("rank", rank)
    g.add_edge(START, "prepare")
    g.add_conditional_edges("prepare", dispatch, ["analyse_resume", "rank"])
    g.add_edge("analyse_resume", "rank")
    g.add_edge("rank", END)
    return g.compile()


screening_graph = build_screening_graph()
