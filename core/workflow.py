"""
Service layer between the Streamlit pages and the LangGraph hiring graph.

Each candidate has one graph thread ("candidate-<id>") saved in the SQLite
checkpointer. Pages never touch the graph directly; they call:

    hr_decision(cid, "approved" | "rejected", note)
    schedule(cid, start, duration_min, mode, location, interviewer, send_invite)
    regenerate_questions(cid)
    interview_outcome(cid, "selected" | "not_selected", note)
    prepare_offer(cid, details)       # first offer, or a revision
    send_offer(cid)
    reset(cid, status)                # "Undo": restart the workflow from a status
    current_step(cid), history(cid)   # for display

Each call checks that the candidate's workflow is paused at the expected step and
resumes it with Command(resume=...). If a thread is missing or out of sync with
the database (e.g. created before an undo), it is restarted from the DB status.
"""
import sqlite3
import threading
from datetime import date, datetime

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from core import config, db

_lock = threading.RLock()
_graph = None
_saver = None

STEP_LABELS = {
    "hr_review": "Waiting for HR review",
    "schedule_interview": "Waiting for interview scheduling",
    "interview_outcome": "Interview: waiting for outcome",
    "prepare_offer": "Waiting for offer details",
    "send_offer": "Offer ready: waiting to send",
    None: "Workflow finished",
}


class WorkflowError(Exception):
    pass


def get_graph():
    """Compiled hiring graph with a SQLite checkpointer (created once per process)."""
    global _graph, _saver
    with _lock:
        if _graph is None:
            from core.graphs.hiring import build_hiring_graph

            config.CHECKPOINT_PATH.parent.mkdir(parents=True, exist_ok=True)
            conn = sqlite3.connect(config.CHECKPOINT_PATH, check_same_thread=False)
            _saver = SqliteSaver(conn)
            _graph = build_hiring_graph(checkpointer=_saver)
        return _graph


def _cfg(cid: int) -> dict:
    return {"configurable": {"thread_id": f"candidate-{cid}"}}


def _paused_step(cid: int) -> str | None:
    snap = get_graph().get_state(_cfg(cid))
    return snap.interrupts[0].value["step"] if snap.interrupts else None


def _started(cid: int) -> bool:
    snap = get_graph().get_state(_cfg(cid))
    return bool(snap.values) or bool(snap.next)


def _start(cid: int):
    get_graph().invoke({"candidate_id": cid, "log": []}, _cfg(cid))


def _restart(cid: int):
    _saver.delete_thread(f"candidate-{cid}")
    _start(cid)


# Which paused steps are consistent with each database status.
_STATUS_STEPS = {
    "shortlisted": {"hr_review"}, "scored": {"hr_review"},
    "approved": {"schedule_interview"},
    "interview_scheduled": {"interview_outcome"},
    "selected": {"prepare_offer", "send_offer"},
}


def _in_sync(cid: int, step: str | None) -> bool:
    cand = db.get_candidate(cid)
    return bool(cand) and step in _STATUS_STEPS.get(cand["status"], {None})


def current_step(cid: int) -> str | None:
    """Step the candidate's workflow is paused at. Starts the workflow if it doesn't
    exist yet, and rebuilds it if it disagrees with the database status."""
    with _lock:
        if not _started(cid):
            _start(cid)
        step = _paused_step(cid)
        if not _in_sync(cid, step):
            _restart(cid)
            step = _paused_step(cid)
        return step


def history(cid: int) -> list[str]:
    snap = get_graph().get_state(_cfg(cid))
    return list(snap.values.get("log", [])) if snap.values else []


def _resume(cid: int, expected: str | tuple[str, ...], payload) -> str:
    expected = (expected,) if isinstance(expected, str) else expected
    with _lock:
        step = current_step(cid)  # also repairs a thread that's out of sync with the DB
        if step not in expected:
            raise WorkflowError(f"This candidate is at '{STEP_LABELS.get(step, step)}', "
                                f"not at '{STEP_LABELS.get(expected[0], expected[0])}'.")
        result = get_graph().invoke(Command(resume=payload), _cfg(cid))
    return result.get("message", "")


# ----------------------------------------------------------------- public actions
def hr_decision(cid: int, decision: str, note: str | None = None) -> str:
    return _resume(cid, "hr_review", {"decision": decision, "note": note})


def schedule(cid: int, start: datetime, duration_min: int, mode: str, location: str,
             interviewer: str, send_invite: bool) -> str:
    return _resume(cid, "schedule_interview", {
        "start": start.isoformat(), "duration_min": duration_min, "mode": mode,
        "location": location, "interviewer": interviewer, "send_invite": send_invite})


def regenerate_questions(cid: int) -> str:
    return _resume(cid, "interview_outcome", {"action": "regenerate_questions"})


def interview_outcome(cid: int, outcome: str, note: str | None = None) -> str:
    return _resume(cid, "interview_outcome", {"action": outcome, "note": note})


def prepare_offer(cid: int, position: str, annual_ctc: str, joining_date: date,
                  accept_by: date, reporting_to: str, work_location: str) -> str:
    details = {"position": position, "annual_ctc": annual_ctc,
               "joining_date": joining_date.isoformat(), "accept_by": accept_by.isoformat(),
               "reporting_to": reporting_to, "work_location": work_location}
    with _lock:
        if current_step(cid) == "send_offer":  # an offer exists: this is a revision
            return _resume(cid, "send_offer", {"action": "revise", "details": details})
        return _resume(cid, "prepare_offer", details)


def send_offer(cid: int) -> str:
    return _resume(cid, "send_offer", {"action": "send"})


def reset(cid: int, status: str):
    """Undo: put the candidate back to `status` and restart their workflow from there."""
    with _lock:
        db.update_candidate_status(cid, status)
        get_graph()
        _restart(cid)


def mermaid() -> str:
    """Mermaid diagram of the hiring graph (for docs)."""
    return get_graph().get_graph().draw_mermaid()
