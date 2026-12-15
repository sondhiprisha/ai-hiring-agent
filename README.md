# AI Hiring Agent

An HR tool that screens resumes against a job description, shortlists the best fits,
and takes each candidate through HR review, interviews and offer letters.

**Stack:** Streamlit · LangChain (Claude or DeepSeek) · LangGraph · pdfplumber ·
SQLite or MySQL · fpdf2 · SMTP

```
HR uploads JD + resumes (Streamlit)         -> views/1_Upload_and_Score.py
  LangGraph SCREENING graph                 -> core/graphs/screening.py
    -> Extract text (pdfplumber)            -> core/extractor.py
    -> Score each resume (LangChain LLM)    -> core/scorer.py, core/llm.py, core/schemas.py
    -> Rank and shortlist (Top N)           -> core/ranker.py
  LangGraph HIRING graph, one per candidate -> core/graphs/hiring.py, core/workflow.py
    -> HR approves or rejects     (pause)   -> views/2_HR_Review.py
    -> Schedule interview         (pause)   -> views/3_Interviews.py, core/scheduler.py
    -> Generate interview questions (LLM)   -> core/questions.py
    -> Interview outcome          (pause)   -> views/3_Interviews.py
    -> Offer letter PDF + send    (pause)   -> views/4_Offer_Letters.py, core/offer_letter.py, core/mailer.py
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for how it fits together and why.

## 1. Setup (Windows / macOS / Linux)

Needs Python 3.10+. No database server needed (SQLite by default).

```bash
python -m venv venv
# Windows: venv\Scripts\activate      macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # Windows: copy .env.example .env
```

Optional, in `.env`: an AI key (`ANTHROPIC_API_KEY` for Claude, or `LLM_PROVIDER=deepseek` +
`DEEPSEEK_API_KEY`) and SMTP settings. Without them the app still runs (see Modes).

## 2. Run

```bash
streamlit run app.py
```

Open http://localhost:8501. To try it with data straight away:

```bash
python scripts/make_sample_data.py --load    # sample JD + 100 fictional resumes, scored
```

## Modes (build and demo without paying or emailing anyone)

| In .env | What happens |
|---------|--------------|
| No AI key for the chosen `LLM_PROVIDER` | **Offline mode**: keyword-overlap scores and template questions. For testing only. |
| No `SMTP_*` | **Dry run**: emails saved to `data/outbox/*.eml` instead of sent. |
| `DB_BACKEND=mysql` | Use MySQL instead of SQLite; run `python scripts/init_db.py --root-password ...` once. |

Gmail SMTP: `smtp.gmail.com`, port `587`, and an **App Password** (Google Account → Security →
2-Step Verification → App passwords). Your normal Gmail password will not work.

## Tests

```bash
pytest -q
```

Cover JSON parsing, score clamping, ranking, PDF failures, the IST→UTC calendar invite, the
LangChain structured-output chain (with a fake model), the screening graph (fan-out, duplicates,
broken files) and the full hiring graph (every pause, the regenerate/revise loops, undo).
No API key, server or SMTP needed.

## Project layout

```
app.py                     entry point: sidebar navigation
views/                     one Streamlit page per stage (+ dashboard with live graph diagrams)
core/graphs/screening.py   LangGraph: prepare -> fan-out analyse_resume -> rank
core/graphs/hiring.py      LangGraph: per-candidate workflow with HR interrupts
core/workflow.py           service the pages call to start/resume candidate workflows
core/llm.py                LangChain chat model + structured-output chains
core/schemas.py            Pydantic schemas the LLM must return
core/scorer.py             scoring prompt + offline fallback
core/questions.py          interview questions prompt + offline fallback
core/extractor.py          pdfplumber + contact detection
core/ranker.py             top-N shortlist
core/pipeline.py           runs the screening graph, streams progress to the UI
core/scheduler.py          interview slot + .ics invite
core/offer_letter.py       offer PDF (template, not AI)
core/mailer.py             SMTP / dry-run outbox
core/db.py                 all SQL (SQLite or MySQL)
core/ui.py                 theme, cards, badges, graph diagrams
core/config.py             all settings from .env
database/                  SQLite + MySQL schemas
scripts/                   init_db.py (MySQL), make_sample_data.py
tests/                     pytest
```
