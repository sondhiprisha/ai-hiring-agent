"""
LangGraph workflows.

- screening.py: one run per upload batch.
      prepare -> (fan-out, one task per resume) analyse_resume -> rank
- hiring.py: one persistent thread per candidate, paused at every HR decision.
      hr_review -> schedule_interview -> generate_questions -> interview_outcome
      -> prepare_offer -> send_offer
"""
