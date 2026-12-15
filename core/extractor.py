"""
Whiteboard step 2: Extract text (pdfplumber).

Important limitation: pdfplumber reads the TEXT layer of a PDF. A scanned resume
(a photo saved as PDF) has no text layer, so we flag it instead of scoring an
empty string as 0 and silently rejecting a possibly good candidate.
"""
import io
import re

import pdfplumber

MIN_TEXT_CHARS = 80  # below this we treat the PDF as scanned / unreadable

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s-]?)?(?:\d[\s-]?){10}")


class ExtractionError(Exception):
    pass


def extract_text_from_pdf(file_bytes: bytes) -> str:
    try:
        with pdfplumber.open(io.BytesIO(file_bytes)) as pdf:
            pages = [(page.extract_text() or "") for page in pdf.pages]
    except Exception as exc:  # corrupt / password-protected PDFs
        raise ExtractionError(f"Could not open PDF: {exc}") from exc
    text = clean_text("\n".join(pages))
    if len(text) < MIN_TEXT_CHARS:
        raise ExtractionError(
            "Almost no text found. This is probably a scanned/image PDF; "
            "ask the candidate for a text-based PDF or add OCR."
        )
    return text


def extract_text(file_name: str, file_bytes: bytes) -> str:
    """Accepts .pdf or .txt (handy for pasting a JD as a file)."""
    name = file_name.lower()
    if name.endswith(".pdf"):
        return extract_text_from_pdf(file_bytes)
    if name.endswith(".txt"):
        return clean_text(file_bytes.decode("utf-8", errors="ignore"))
    raise ExtractionError(f"Unsupported file type: {file_name} (use PDF or TXT)")


def clean_text(text: str) -> str:
    text = text.replace("\x00", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def find_email(text: str) -> str | None:
    m = EMAIL_RE.search(text)
    return m.group(0) if m else None


def find_phone(text: str) -> str | None:
    m = PHONE_RE.search(text)
    return re.sub(r"\s+", " ", m.group(0)).strip() if m else None


def guess_name(text: str) -> str | None:
    """First short line without digits/@ is usually the name."""
    for line in text.splitlines()[:5]:
        line = line.strip()
        if 2 <= len(line.split()) <= 4 and not re.search(r"[\d@|:]", line):
            return line.title()
    return None
