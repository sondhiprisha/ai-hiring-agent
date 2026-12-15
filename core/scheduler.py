"""
Whiteboard step 6: Schedule interviews.

The whiteboard didn't name a tool for this step, so the design is:
  HR picks a slot -> saved in MySQL -> candidate gets an email invite with a
  calendar (.ics) attachment that opens in Google Calendar / Outlook.
Google Calendar API integration can replace the .ics later if needed.
"""
import uuid
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from core import config, db, mailer


def _ics_escape(s: str) -> str:
    return (s or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def build_ics(summary: str, start_local: datetime, duration_min: int, location: str,
              description: str, organizer_email: str, attendee_email: str) -> bytes:
    tz = ZoneInfo(config.TIMEZONE)
    start_utc = start_local.replace(tzinfo=tz).astimezone(timezone.utc)
    end_utc = start_utc + timedelta(minutes=duration_min)
    fmt = "%Y%m%dT%H%M%SZ"
    lines = [
        "BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//AI Hiring Agent//EN", "METHOD:REQUEST",
        "BEGIN:VEVENT",
        f"UID:{uuid.uuid4()}@ai-hiring-agent",
        f"DTSTAMP:{datetime.now(timezone.utc).strftime(fmt)}",
        f"DTSTART:{start_utc.strftime(fmt)}",
        f"DTEND:{end_utc.strftime(fmt)}",
        f"SUMMARY:{_ics_escape(summary)}",
        f"LOCATION:{_ics_escape(location)}",
        f"DESCRIPTION:{_ics_escape(description)}",
        f"ORGANIZER:mailto:{organizer_email}",
        f"ATTENDEE;ROLE=REQ-PARTICIPANT;RSVP=TRUE:mailto:{attendee_email}",
        "END:VEVENT", "END:VCALENDAR",
    ]
    return ("\r\n".join(lines) + "\r\n").encode("utf-8")


def schedule_interview(candidate: dict, job: dict, start_local: datetime, duration_min: int,
                       mode: str, location: str, interviewer: str,
                       questions: list | None = None, send_invite: bool = True) -> tuple[int, str]:
    if candidate["status"] not in ("approved", "interview_scheduled"):
        raise ValueError("Only HR-approved candidates can be scheduled.")
    interview_id = db.create_interview(candidate["id"], start_local, duration_min, mode,
                                       location, interviewer, questions)
    result = "Saved (invite not sent)"
    if send_invite:
        when = start_local.strftime("%A, %d %B %Y at %I:%M %p")
        body = (
            f"Dear {candidate['name']},\n\n"
            f"Thank you for applying for the {job['title']} role at {config.COMPANY_NAME}.\n"
            f"We are pleased to invite you to an interview.\n\n"
            f"Date & time : {when} ({config.TIMEZONE})\n"
            f"Duration    : {duration_min} minutes\n"
            f"Mode        : {mode}\n"
            f"Where/link  : {location}\n"
            f"Interviewer : {interviewer}\n\n"
            f"A calendar invite is attached. Please reply to confirm your availability.\n\n"
            f"Regards,\n{config.HR_NAME}\n{config.COMPANY_NAME}"
        )
        ics = build_ics(f"Interview: {job['title']} - {config.COMPANY_NAME}", start_local,
                        duration_min, location, f"Interview with {interviewer}",
                        config.SMTP_FROM or "hr@example.com", candidate["email"])
        result = mailer.send_email(candidate["email"],
                                   f"Interview invitation - {job['title']} | {config.COMPANY_NAME}",
                                   body, [("interview.ics", ics, "text/calendar")])
        db.mark_invite_sent(interview_id)
    return interview_id, result
