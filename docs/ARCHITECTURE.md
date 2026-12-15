# Architecture notes

The code follows the whiteboard exactly. Where the whiteboard was silent or
technically wrong, this is what was done and why.

## Candidate status flow (stored in MySQL `candidates.status`)

```
upload -> scored -> shortlisted -> approved -> interview_scheduled -> selected -> offered
                         |             |                                  |
                         +-> rejected  +-> (HR can undo)                  +-> not_selected
extraction_failed  (scanned / broken PDF, never scored)
score_failed       (DeepSeek call failed; "Retry failed scoring" button)
```

## Changes / additions to the whiteboard

1. **MySQL stores everything, not only steps 4-6.** The bracket on the board covers rank to
   schedule, but jobs, extracted text and scores must be saved too, or a browser refresh
   loses the whole batch and nothing is auditable.

2. **Scanned PDFs are flagged, not scored.** pdfplumber reads only the text layer. A scanned
   resume returns empty text; scoring it would give ~0 and silently reject a real person.
   Next step if you need it: OCR (e.g. pytesseract) in `extractor.py`.

3. **Top 3 is a setting (Top N per job).** Hard-coding 3 breaks the day HR wants 5.

4. **HR can go beyond the shortlist.** If HR rejects the top 3, the "Show all ranked
   candidates" toggle lets them approve #4, #5...

5. **Schedule interviews had no tool on the board.** Implemented as: slot saved in MySQL + email
   invite with an `.ics` calendar file. Google Calendar API can replace this later.

6. **Added an interview-outcome step (Selected / Not selected).** The board goes from
   "generate questions" straight to "offer letter", which would mean offering everyone who
   was interviewed. Only `selected` candidates can get an offer.

7. **SMTP doesn't generate anything.** Offer letter = PDF from a fixed template (fpdf2), then
   sent via SMTP. The letter is intentionally NOT written by the LLM: salary and terms must
   come from HR, never from a model.

8. **AI scores come with reasons.** DeepSeek returns score + matched skills + missing skills +
   summary as strict JSON at temperature 0. The prompt tells it to ignore name, gender, age,
   religion, caste, photo and college prestige. Output is validated and clamped in
   `scorer.normalise()` because models do return junk sometimes.

## Known limits (be honest about these before a demo)

- LLM scores are not perfectly repeatable or bias-free. HR approval is the safety net; keep it.
- Resume text is truncated to `MAX_RESUME_CHARS` (default 12,000) to control cost.
- Processing is sequential; 100 resumes = 100 API calls one after another (a few minutes).
  Parallelise with a thread pool only after the rest works.
- No login. Anyone who can open the Streamlit URL can see candidate data. Add
  authentication before putting this on a server; this is personal data (India's DPDP Act
  applies).
