"""
Glue for whiteboard steps 1-4:
  HR uploads JD + resumes -> extract text -> score each resume -> rank & shortlist.
Every candidate is saved to the database as soon as it's processed, so one bad
PDF or one API error doesn't lose the rest of the batch.

Large batches (e.g. 100 resumes): text extraction + AI scoring run in a small
thread pool (SCORING_WORKERS in .env), because each resume mostly waits on the
AI API. Database writes and progress updates stay on the calling thread.
"""
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Callable

from core import config, db, extractor, ranker, scorer


def _analyse(jd_text: str, file_name: str, data: bytes) -> dict:
    """Worker-thread step: extract + score one resume. No DB or UI calls here."""
    try:
        text = extractor.extract_text(file_name, data)
    except extractor.ExtractionError as exc:
        return {"file": file_name, "text": "", "status": "extraction_failed", "error": str(exc),
                "result": {"summary": str(exc), "name": Path(file_name).stem}}
    try:
        result = scorer.score_resume(jd_text, text)
    except Exception as exc:  # API down, bad key, rate limit...
        err = f"Scoring failed: {exc}"
        return {"file": file_name, "text": text, "status": "score_failed", "error": err,
                "result": {"summary": err,
                           "name": extractor.guess_name(text) or Path(file_name).stem,
                           "email": extractor.find_email(text)}}
    return {"file": file_name, "text": text, "status": "scored", "error": None, "result": result}


def process_resumes(job_id: int, files: list[tuple[str, bytes]],
                    progress: Callable[[int, int, str], None] | None = None) -> dict:
    job = db.get_job(job_id)
    if not job:
        raise ValueError(f"Job {job_id} not found")
    summary = {"scored": 0, "failed": [], "skipped": []}
    seen = {c["file_name"] for c in db.list_candidates(job_id)}

    # Drop files already in this job, and repeated names inside this batch, so
    # clicking the button twice (or selecting a file twice) never duplicates candidates.
    todo = []
    for file_name, data in files:
        if file_name in seen:
            summary["skipped"].append(file_name)
            continue
        seen.add(file_name)
        # keep a copy of the original file
        (Path(config.UPLOAD_DIR) / f"job{job_id}_{Path(file_name).name}").write_bytes(data)
        todo.append((file_name, data))

    total, done = len(todo), 0
    workers = max(1, min(config.SCORING_WORKERS, total or 1))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(_analyse, job["description"], name, data) for name, data in todo]
        for fut in as_completed(futures):
            r = fut.result()
            db.insert_candidate(job_id, r["file"], r["text"], r["result"], status=r["status"])
            if r["status"] == "scored":
                summary["scored"] += 1
            else:
                summary["failed"].append((r["file"], r["error"]))
            done += 1
            if progress:
                progress(done, total, r["file"])

    rerank(job_id)
    return summary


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
