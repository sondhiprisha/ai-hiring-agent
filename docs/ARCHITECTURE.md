# Architecture

## 1. Layers

```
UI          Streamlit pages (views/) + shared look (core/ui.py)
              │  pages call core.pipeline (screening) and core.workflow (hiring)
WORKFLOWS   LangGraph: screening graph (per batch), hiring graph (per candidate)
              │  graph nodes call plain Python modules
LOGIC       extractor · scorer · questions · ranker · scheduler · offer_letter · mailer
              │
AI          LangChain (core/llm.py): Claude or DeepSeek, structured output -> Pydantic
DATA        core/db.py: SQLite (default) or MySQL  ·  LangGraph checkpoints: data/workflows.db
```

Pages never call the AI, the database rules or the email code directly for a hiring step;
they resume a workflow. All settings come from `.env` via `core/config.py`.

## 2. LangChain: the AI layer (`core/llm.py`, `core/schemas.py`)

- `get_chat_model()` returns `ChatAnthropic` (Claude) or `ChatDeepSeek` depending on
  `LLM_PROVIDER`. No other file knows which provider is used.
- `structured_chain(prompt, Schema)` = `prompt | model.with_structured_output(Schema)`,
  with a fallback chain (`prompt | model | text -> lenient JSON -> Schema`) via
  `.with_fallbacks()`. Results are validated Pydantic objects (`ResumeScore`, `QuestionSet`).
- Claude uses `method="json_schema"` (native structured outputs). Claude Sonnet 5.5 rejects
  forced tool use and custom temperature, so `function_calling` and `temperature` are avoided.
  DeepSeek uses JSON mode.
- No key → offline mode: keyword scoring and template questions, so the app runs for free.

## 3. LangGraph: the screening graph (`core/graphs/screening.py`)

```
START -> prepare --(Send, one task per resume)--> analyse_resume (parallel) -> rank -> END
```

- `prepare`: skip files already in the job or repeated in the batch; save originals.
- `analyse_resume`: extract (pdfplumber) + score (LangChain) + save the candidate at once,
  so one bad file or API error never loses the batch. Runs with
  `max_concurrency = SCORING_WORKERS` (default 8).
- Progress: each task emits an event on LangGraph's `custom` stream; `core/pipeline.py`
  turns the stream into the progress bar.
- `rank`: rank the job, mark the top N (set per job, editable on the upload page) as shortlisted.

## 4. LangGraph: the hiring graph (`core/graphs/hiring.py`, `core/workflow.py`)

One persistent thread per candidate (`candidate-<id>`), saved by `SqliteSaver`.

```
START --route by DB status--> hr_review ⏸ --approved--> schedule_interview ⏸
                                  └─rejected─> END              │
                                              generate_questions (LLM) <──┐ regenerate
                                                        │                 │
                                              interview_outcome ⏸ ───────┘
                                     not_selected ─> END  │ selected
                                              prepare_offer ⏸ <──┐ revise
                                                        │        │
                                              send_offer ⏸ ──────┘ (also retries if sending fails)
                                                        │ sent
                                                       END
```

- ⏸ nodes call `interrupt()`: the graph pauses and its state is checkpointed. The page
  resumes it with `Command(resume=<HR input>)`. Paused workflows survive restarts.
- Nodes do side effects only after `interrupt()` returns, because LangGraph re-runs a
  paused node from the top when it resumes.
- START routes by the candidate's database status, so candidates created earlier (or
  reset with Undo) join at the right step. `core/workflow.py` rebuilds a thread that
  disagrees with the database, and refuses actions at the wrong step (e.g. a
  double-clicked Approve).
- Every step appends to the thread's `log`, shown as "Workflow history" in the UI.
- The Dashboard draws both graphs from the compiled LangGraph objects.

## 5. Candidate status (database `candidates.status`)

```
scored -> shortlisted -> approved -> interview_scheduled -> selected -> offered
               │             │                                 │
               └-> rejected  └-> (HR can undo)                 └-> not_selected
extraction_failed  (scanned / broken PDF, never scored)
score_failed       (AI call failed; "Retry failed scoring" button)
```

The status is what pages list by; the hiring graph is what moves it.

## 6. Design decisions

1. **Everything is stored**, not just the final steps: jobs, resume text, scores, decisions,
   interviews and offers. A refresh never loses a batch, and decisions are auditable.
2. **Scanned PDFs are flagged, not scored.** pdfplumber reads only the text layer; scoring
   empty text would silently reject a real person. OCR is the next step if needed.
3. **Top N is a per-job setting**, editable at upload time; changing it re-ranks at once.
4. **HR can go beyond the shortlist** ("Show all ranked candidates").
5. **Interviews**: slot saved + email with an `.ics` calendar invite (works with Outlook
   and Google without an API).
6. **Interview outcome step** (Selected / Not selected): only selected candidates get offers.
7. **Offer letters are templates, not AI.** Salary and terms come from HR, never a model.
8. **AI scores come with reasons** (matched/missing skills, summary), a fixed rubric
   (skills 40, experience 30, projects 20, education 10), and an instruction to ignore name,
   gender, age, religion, caste, photo and college. Output is validated and clamped.
9. **Human in the loop by design**: the hiring graph cannot move a candidate past any HR
   decision without an explicit resume from the UI.

## 7. Known limits

- LLM scores are not perfectly repeatable or bias-free. HR approval is the safety net.
- Resume text is truncated to `MAX_RESUME_CHARS` (default 12,000) to control cost.
- No login: anyone who can open the URL can see candidate data. Add authentication
  before deploying; resumes are personal data (India's DPDP Act applies).
- Offline scoring is for testing only.
