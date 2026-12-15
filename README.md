# AI Hiring Agent

Streamlit + pdfplumber + DeepSeek AI + MySQL + SMTP, built step for step from the
architecture whiteboard:

```
HR uploads JD + resumes (Streamlit)        -> views/1_Upload_and_Score.py
  -> Extract text (pdfplumber)             -> core/extractor.py
  -> Score each resume (DeepSeek AI)       -> core/scorer.py, core/llm.py
  -> Rank and shortlist (Top N by score)   -> core/ranker.py, core/pipeline.py
  -> HR approves or rejects (MySQL)        -> views/2_HR_Review.py, core/db.py
  -> Schedule interviews                   -> views/3_Interviews.py, core/scheduler.py
  -> Generate interview questions (DeepSeek) -> core/questions.py
  -> Generate offer letter + send (SMTP)   -> views/4_Offer_Letters.py, core/offer_letter.py, core/mailer.py
```

See `docs/ARCHITECTURE.md` for the design decisions and what was added to the whiteboard.

## 1. Setup (Windows / macOS / Linux)

Needs Python 3.10+ and MySQL 8 (or MariaDB 10.6+).

```bash
python -m venv venv
# Windows: venv\Scripts\activate      macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # Windows: copy .env.example .env
```

Edit `.env`: set `DB_PASSWORD` (and the DeepSeek key / SMTP when you have them).

## 2. Create the database

Either let the script create the user + tables (uses your MySQL root password once):

```bash
python scripts/init_db.py --root-password YOUR_MYSQL_ROOT_PASSWORD
```

or run `database/schema.sql` yourself in MySQL Workbench and point `.env` at a user you made.

## 3. Run

```bash
streamlit run app.py
```

Open http://localhost:8501. Use the files in `sample_test_data.zip` to try the full flow.

## Modes (so you can build without paying or spamming anyone)

| Missing in .env     | What happens |
|---------------------|--------------|
| `DEEPSEEK_API_KEY`  | **Offline mode**: keyword-overlap scores and template questions. For testing only. |
| `SMTP_*`            | **Dry run**: emails saved to `data/outbox/*.eml` instead of sent. Open them in Outlook/Thunderbird to check. |

Gmail SMTP: `smtp.gmail.com`, port `587`, and an **App Password** (Google Account → Security →
2-Step Verification → App passwords). Your normal Gmail password will not work.

## Tests

```bash
pytest -q
```

Unit tests cover JSON parsing of model output, score clamping, ranking/tie-breaks, PDF
extraction failures and the IST→UTC calendar invite. They need no DB, key or SMTP.

## Project layout

```
app.py                  entry point: sidebar navigation
views/0_Dashboard.py    dashboard: hiring funnel + stage overview
.streamlit/config.toml  theme (colours, font)
assets/                 logo
views/                  one Streamlit page per stage
core/config.py          all settings from .env
core/db.py              all SQL (PyMySQL)
core/extractor.py       pdfplumber + contact detection
core/llm.py             DeepSeek client (OpenAI-compatible SDK)
core/scorer.py          resume scoring prompt + offline fallback
core/ranker.py          top-N shortlist
core/pipeline.py        steps 1-4 glue
core/scheduler.py       interview slot + .ics invite
core/questions.py       tailored interview questions
core/offer_letter.py    offer PDF (template, not AI)
core/mailer.py          SMTP / dry-run outbox
database/schema.sql     tables
scripts/init_db.py      creates DB, user, tables
tests/                  pytest
```
