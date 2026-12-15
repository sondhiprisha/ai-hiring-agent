"""
Entry points for whiteboard steps 1-4 (upload -> extract -> score -> rank & shortlist).

The work itself is the LangGraph screening graph (core/graphs/screening.py): it fans
out one task per resume, runs them in parallel (SCORING_WORKERS), saves each
candidate as soon as it's done, then ranks the job. This module just runs the graph
and turns its live stream into progress callbacks for the UI.
"""
from typing import Callable

from core import config, db, ranker, scorer


def process_resumes(job_id: int, files: list[tuple[str, bytes]],
                    progress: Callable[[int, int, str], None] | None = None) -> dict:
    from core.graphs.screening import screening_graph

    inputs = {"job_id": job_id, "files": [{"name": n, "data": d} for n, d in files], "results": []}
    run_config = {"max_concurrency": config.SCORING_WORKERS}
    done, total, final = 0, None, {}
    # "custom" = progress events emitted by analyse_resume; "values" = graph state
    for mode, chunk in screening_graph.stream(inputs, run_config, stream_mode=["custom", "values"]):
        if mode == "values":
            final = chunk
            total = chunk.get("total", total)
        elif progress:
            done += 1
            progress(done, max(total or 0, done), chunk["file"])
    results = final.get("results", [])
    return {
        "scored": sum(r["status"] == "scored" for r in results),
        "failed": [(r["file"], r["error"]) for r in results if r["status"] != "scored"],
        "skipped": final.get("skipped", []),
    }


def rerank(job_id: int):
    job = db.get_job(job_id)
    ranked = ranker.rank_candidates(db.list_candidates(job_id), job["top_n"])
    if ranked:
        db.save_ranking(ranked)


def retry_failed_scoring(job_id: int) -> int:
    """Re-score candidates whose AI call failed earlier (e.g. API key was wrong)."""
    job = db.get_job(job_id)
    fixed = 0
    for c in db.list_candidates(job_id, ["score_failed"]):
        try:
            result = scorer.score_resume(job["description"], c["resume_text"])
        except Exception:
            continue
        db.update_score(c["id"], result)
        fixed += 1
    rerank(job_id)
    return fixed
