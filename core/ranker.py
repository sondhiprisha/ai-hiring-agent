"""
Whiteboard step 4: Rank and shortlist (Top N by score).

Top N is a setting per job, not a hard-coded 3. Ties are broken by
experience, then by upload order, so the ranking is deterministic.
"""


def rank_candidates(candidates: list[dict], top_n: int) -> list[dict]:
    """Input: candidate rows with id, score, experience_years, status.
    Output: [{'id', 'rank_position', 'status'}] for every scoreable candidate.
    Candidates HR already decided on keep their status."""
    locked = {"approved", "rejected", "interview_scheduled", "selected", "not_selected", "offered"}
    scoreable = [c for c in candidates if c.get("score") is not None
                 and c.get("status") not in ("extraction_failed", "score_failed")]
    ordered = sorted(
        scoreable,
        key=lambda c: (-float(c["score"]), -float(c.get("experience_years") or 0), c["id"]),
    )
    out = []
    for i, c in enumerate(ordered, start=1):
        if c.get("status") in locked:
            status = c["status"]
        else:
            status = "shortlisted" if i <= top_n else "scored"
        out.append({"id": c["id"], "rank_position": i, "status": status})
    return out
