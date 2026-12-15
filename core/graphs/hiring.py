"""
Hiring graph (whiteboard steps 5-8): one persistent LangGraph thread per candidate.

                      +------------------- rejected ------------------------> END
    START --route--> hr_review (HR) --approved--> schedule_interview (HR)
                                                          |
                         +--------------------------------v
                         |                       generate_questions <---+
                         |                                |            | regenerate
                         |                       interview_outcome (HR) +
                         |                                |
                         |         not_selected <---------+---------> selected
                         |              |                                 |
                         |             END                     prepare_offer (HR) <--+
                         |                                                |          | revise
                         |                                        send_offer (HR) ---+
                         |                                                |
                         +-------------------------------------------->  END (offered)

"(HR)" nodes call LangGraph's interrupt(): the graph pauses, its state is saved by
the SQLite checkpointer (data/workflows.db), and the Streamlit page resumes it with
Command(resume=<HR's input>). A paused workflow survives closing the browser or
restarting the app.

START routes by the candidate's current database status, so candidates scored
before this graph existed (or whose workflow was reset) join at the right step.

On resume, LangGraph re-runs the paused node from the top and interrupt() returns
HR's input, so every node does its side effects only AFTER its interrupt() call.
"""
import operator
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Annotated, TypedDict

from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from core import config, db, mailer, offer_letter, questions, scheduler


class HiringState(TypedDict, total=False):
    candidate_id: int
    decision: str                 # approved | rejected
    interview_id: int
    outcome: str                  # selected | not_selected | regenerate
    offer_id: int
    offer_details: dict | None    # set by send_offer when HR revises the offer
    accept_by: str                # ISO date the candidate must accept by
    offer_action: str             # sent | revise | failed
    message: str                  # last result, shown in the UI
    log: Annotated[list[str], operator.add]   # audit trail of every step


def _cand(state) -> dict:
    return db.get_candidate(state["candidate_id"])


def _job(cand) -> dict:
    return db.get_job(cand["job_id"])


def _stamp(text: str) -> list[str]:
    return [f"{datetime.now():%Y-%m-%d %H:%M} {text}"]


# ---------------------------------------------------------------- routing at START
def route_start(state: HiringState) -> str:
    cand = _cand(state)
    status = cand["status"] if cand else None
    if status in ("shortlisted", "scored"):
        return "hr_review"
    if status == "approved":
        return "schedule_interview"
    if status == "interview_scheduled":
        iv = db.get_latest_interview(cand["id"])
        return "interview_outcome" if iv and iv.get("questions") else "generate_questions"
    if status == "selected":  # an offer PDF made before this workflow existed -> ready to send
        offer = db.get_offer(cand["id"])
        return "send_offer" if offer and offer.get("pdf_path") and Path(offer["pdf_path"]).exists()             else "prepare_offer"
    return END  # rejected, not_selected, offered, failed extraction/scoring


# ---------------------------------------------------------------- step 5: HR review
def hr_review(state: HiringState) -> dict:
    answer = interrupt({"step": "hr_review", "candidate_id": state["candidate_id"]})
    decision = answer["decision"]
    if decision not in ("approved", "rejected"):
        raise ValueError(f"Unknown HR decision: {decision}")
    db.update_candidate_status(state["candidate_id"], decision, answer.get("note") or None)
    return {"decision": decision, "message": f"Candidate {decision}.",
            "log": _stamp(f"HR {decision}" + (f": {answer['note']}" if answer.get("note") else ""))}


def after_hr_review(state: HiringState) -> str:
    return "schedule_interview" if state["decision"] == "approved" else END


# ---------------------------------------------------------------- step 6: schedule
def schedule_interview(state: HiringState) -> dict:
    d = interrupt({"step": "schedule_interview", "candidate_id": state["candidate_id"]})
    cand = _cand(state)
    start = datetime.fromisoformat(d["start"])
    try:
        interview_id, msg = scheduler.schedule_interview(
            cand, _job(cand), start, int(d["duration_min"]), d["mode"], d["location"],
            d["interviewer"], send_invite=bool(d.get("send_invite")) and bool(cand.get("email")))
    except Exception as exc:  # e.g. SMTP failure after the slot was saved
        iv = db.get_latest_interview(cand["id"])
        interview_id, msg = (iv["id"] if iv else None), f"Interview saved, but the invite failed: {exc}"
    return {"interview_id": interview_id, "message": msg,
            "log": _stamp(f"Interview scheduled for {start:%d %b %Y %I:%M %p}. {msg}")}


# ---------------------------------------------------------------- step 7: questions
def generate_questions(state: HiringState) -> dict:
    cand = _cand(state)
    iv = db.get_latest_interview(cand["id"])
    try:
        qs = questions.generate_questions(_job(cand)["description"], cand)
        db.update_interview_questions(iv["id"], qs)
        msg = f"Generated {len(qs)} interview questions."
    except Exception as exc:  # HR can retry from the interview_outcome step
        msg = f"Question generation failed: {exc}"
    return {"message": msg, "log": _stamp(msg)}


def interview_outcome(state: HiringState) -> dict:
    answer = interrupt({"step": "interview_outcome", "candidate_id": state["candidate_id"]})
    action = answer["action"]
    if action == "regenerate_questions":
        return {"outcome": "regenerate", "log": _stamp("HR asked for new questions")}
    if action not in ("selected", "not_selected"):
        raise ValueError(f"Unknown interview outcome: {action}")
    db.update_candidate_status(state["candidate_id"], action, answer.get("note") or None)
    return {"outcome": action, "message": f"Marked {action.replace('_', ' ')}.",
            "log": _stamp(f"Interview outcome: {action}")}


def after_interview(state: HiringState) -> str:
    return {"regenerate": "generate_questions", "selected": "prepare_offer"}.get(
        state["outcome"], END)


# ---------------------------------------------------------------- step 8: offer
def _make_offer(cand: dict, d: dict) -> tuple[int, str]:
    joining, accept_by = date.fromisoformat(d["joining_date"]), date.fromisoformat(d["accept_by"])
    path = offer_letter.generate_offer_pdf(cand, d["position"], d["annual_ctc"], joining,
                                           d["reporting_to"], d["work_location"], accept_by)
    offer_id = db.create_offer(cand["id"], d["position"], d["annual_ctc"], joining, path)
    return offer_id, path.name


def prepare_offer(state: HiringState) -> dict:
    d = state.get("offer_details")
    if not d:  # first time: wait for HR to enter salary, dates, etc.
        d = interrupt({"step": "prepare_offer", "candidate_id": state["candidate_id"]})
    offer_id, fname = _make_offer(_cand(state), d)
    return {"offer_id": offer_id, "offer_details": None,
            "accept_by": d["accept_by"], "message": f"Generated {fname}. Review it, then send.",
            "log": _stamp(f"Offer letter generated: {d['position']}, {d['annual_ctc']}")}


def send_offer(state: HiringState) -> dict:
    answer = interrupt({"step": "send_offer", "candidate_id": state["candidate_id"],
                        "offer_id": state.get("offer_id")})
    if answer["action"] == "revise":
        return {"offer_action": "revise", "offer_details": answer["details"],
                "log": _stamp("HR revised the offer")}
    cand = _cand(state)
    offer = db.get_offer(cand["id"])
    accept_by = (date.fromisoformat(state["accept_by"]) if state.get("accept_by")
                 else date.today() + timedelta(days=7))
    try:
        pdf = Path(offer["pdf_path"])
        msg = mailer.send_email(
            cand["email"], f"Offer of employment - {offer['position']} | {config.COMPANY_NAME}",
            offer_letter.offer_email_body(cand["name"], offer["position"], accept_by),
            [(pdf.name, pdf.read_bytes(), "application/pdf")])
    except Exception as exc:  # stay on this step so HR can retry
        return {"offer_action": "failed", "message": f"Sending failed: {exc}",
                "log": _stamp(f"Offer sending failed: {exc}")}
    db.mark_offer_sent(offer["id"], cand["id"])
    return {"offer_action": "sent", "message": msg, "log": _stamp(f"Offer sent. {msg}")}


def after_send(state: HiringState) -> str:
    return {"revise": "prepare_offer", "failed": "send_offer"}.get(state["offer_action"], END)


# ---------------------------------------------------------------- build
def build_hiring_graph(checkpointer=None):
    g = StateGraph(HiringState)
    for name, fn in [("hr_review", hr_review), ("schedule_interview", schedule_interview),
                     ("generate_questions", generate_questions),
                     ("interview_outcome", interview_outcome),
                     ("prepare_offer", prepare_offer), ("send_offer", send_offer)]:
        g.add_node(name, fn)
    g.add_conditional_edges(START, route_start, ["hr_review", "schedule_interview",
                                                 "generate_questions", "interview_outcome",
                                                 "prepare_offer", "send_offer", END])
    g.add_conditional_edges("hr_review", after_hr_review, ["schedule_interview", END])
    g.add_edge("schedule_interview", "generate_questions")
    g.add_edge("generate_questions", "interview_outcome")
    g.add_conditional_edges("interview_outcome", after_interview,
                            ["generate_questions", "prepare_offer", END])
    g.add_edge("prepare_offer", "send_offer")
    g.add_conditional_edges("send_offer", after_send, ["prepare_offer", "send_offer", END])
    return g.compile(checkpointer=checkpointer)
