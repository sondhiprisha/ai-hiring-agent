"""
Generate a sample job description + N fictional resume PDFs, and (optionally)
load them into the app exactly like the Upload & Score page does.

Usage:
    python scripts/make_sample_data.py              # writes sample_data/ only
    python scripts/make_sample_data.py --load       # also creates the job + scores all resumes
    python scripts/make_sample_data.py --count 50 --load

All people are fictional and every email is @example.com, so nothing can ever be
sent to a real person, even with SMTP configured.
"""
import argparse
import random
import sys
from pathlib import Path

from fpdf import FPDF

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

OUT = ROOT / "sample_data"

JOB_TITLE = "Senior Python Backend Developer"
JD = """Senior Python Backend Developer - Bengaluru (Hybrid)

About the role
We are looking for a Senior Python Backend Developer to design, build and scale the APIs
behind our hiring and payroll products, used by 2,000+ companies.

Responsibilities
- Design and build REST API services in Python using Django and FastAPI.
- Model data in PostgreSQL and use Redis for caching and background queues.
- Containerise services with Docker and deploy them on AWS (ECS, RDS, S3).
- Write unit testing suites and maintain CI/CD pipelines with Git-based workflows.
- Review code, mentor junior developers and work in an Agile team.
- Troubleshoot production issues on Linux servers.

Requirements
- 4+ years of professional backend development with Python.
- Strong Django or FastAPI experience; solid SQL and PostgreSQL skills.
- Hands-on with Docker, AWS, Redis, Git and Linux.
- Experience with unit testing and CI/CD.

Nice to have
- Kubernetes, Celery/Airflow, GraphQL.
- Exposure to machine learning or LLM-based features.

Compensation: INR 18-30 LPA based on experience.
"""

FIRST = ["Aarav", "Vivaan", "Aditya", "Vihaan", "Arjun", "Sai", "Reyansh", "Krishna", "Ishaan",
         "Rohan", "Kabir", "Ananya", "Diya", "Aadhya", "Saanvi", "Myra", "Ira", "Kiara", "Meera",
         "Priya", "Neha", "Pooja", "Riya", "Sneha", "Kavya", "Rahul", "Vikram", "Siddharth",
         "Nikhil", "Karthik", "Farhan", "Zoya", "Imran", "Sara", "Joseph", "Maria", "Daniel",
         "Harpreet", "Gurpreet", "Tenzin", "Lakshmi", "Venkat", "Anjali", "Deepak", "Manish",
         "Shreya", "Tanvi", "Yash", "Varun", "Aisha"]
LAST = ["Sharma", "Verma", "Iyer", "Nair", "Reddy", "Patel", "Shah", "Gupta", "Mehta", "Rao",
        "Menon", "Kulkarni", "Joshi", "Desai", "Chatterjee", "Banerjee", "Das", "Singh", "Kaur",
        "Khan", "Ahmed", "Fernandes", "D'Souza", "Pillai", "Bhat", "Hegde", "Mishra", "Pandey",
        "Agarwal", "Saxena"]
CITIES = ["Bengaluru", "Hyderabad", "Pune", "Chennai", "Mumbai", "Gurugram", "Noida", "Kochi",
          "Ahmedabad", "Kolkata"]
COMPANIES = ["Finlytics", "CloudKart", "PayWave", "MedTrack Labs", "ShopSphere", "DataNest",
             "QuickHire", "LogiTech Systems", "EduSpark", "GreenGrid Energy", "TravelMint",
             "InsureEase", "AgroSense", "StreamBox", "UrbanRide"]
COLLEGES = ["NIT Trichy", "VIT Vellore", "Pune University", "Anna University", "BITS Pilani",
            "Manipal Institute of Technology", "IIIT Hyderabad", "Delhi Technological University",
            "Jadavpur University", "Osmania University"]

CORE = ["Python", "Django", "FastAPI", "PostgreSQL", "REST API", "Docker", "AWS", "Redis", "Git",
        "Linux", "Unit testing", "CI/CD", "SQL", "Agile"]
EXTRA = ["Kubernetes", "Airflow", "GraphQL", "Flask", "MongoDB", "Machine learning", "LLM",
         "LangChain", "Pandas", "NumPy", "Celery", "Terraform"]
OTHER_STACK = ["Java", "JavaScript", "TypeScript", "React", "Node.js", "HTML", "CSS", "C#",
               "Azure", "Excel", "Power BI", "Tableau", "Go", "MySQL", "GCP"]

PROFILES = [  # (weight, label, core skill range, years range, title)
    (25, "strong", (10, 14), (5, 11), "Senior Backend Engineer"),
    (35, "good", (6, 10), (3, 7), "Backend Developer"),
    (25, "partial", (3, 6), (1, 5), "Software Engineer"),
    (15, "offtrack", (0, 2), (1, 8), "Frontend / Analytics Engineer"),
]


def _ascii(s: str) -> str:
    return s.encode("latin-1", "replace").decode("latin-1")


def make_resume(rng: random.Random, i: int) -> tuple[str, str]:
    profile = rng.choices(PROFILES, weights=[p[0] for p in PROFILES])[0]
    _, label, core_rng, yrs_rng, title = profile
    first, last = rng.choice(FIRST), rng.choice(LAST)
    name = f"{first} {last}"
    years = rng.randint(*yrs_rng)
    core = rng.sample(CORE, rng.randint(*core_rng))
    extra = rng.sample(EXTRA, rng.randint(0, 3))
    other = rng.sample(OTHER_STACK, rng.randint(1, 4) if label != "offtrack" else rng.randint(4, 7))
    skills = core + extra + other
    rng.shuffle(skills)
    email = f"{first}.{last}{i}".lower().replace("'", "") + "@example.com"
    phone = f"+91 9{rng.randint(100000000, 999999999)}"
    city = rng.choice(CITIES)

    jobs, remaining, end_year = [], years, 2026
    while remaining > 0 and len(jobs) < 3:
        span = min(remaining, rng.randint(2, 4))
        uses = rng.sample(skills, min(3, len(skills)))
        jobs.append((rng.choice(COMPANIES), f"{end_year - span} - {'Present' if not jobs else end_year}",
                     span, uses))
        end_year -= span
        remaining -= span

    lines = [
        name,
        f"{title}",
        f"Email: {email} | Phone: {phone} | {city}",
        "",
        "SUMMARY",
        f"{title} with {years} years of experience building software. "
        f"Comfortable with {', '.join(skills[:3])} and shipping features end to end.",
        "",
        "SKILLS",
        ", ".join(skills),
        "",
        "EXPERIENCE",
    ]
    for company, period, span, uses in jobs:
        lines += [
            f"{company} - {period} ({span} years)",
            f"- Built and maintained services using {uses[0]}"
            + (f" and {uses[1]}" if len(uses) > 1 else "") + ".",
            f"- Improved performance of key workflows by {rng.randint(15, 60)}%"
            + (f" using {uses[2]}." if len(uses) > 2 else "."),
            f"- Worked with a team of {rng.randint(3, 12)} engineers in two-week sprints.",
            "",
        ]
    lines += [
        "PROJECTS",
        f"- {rng.choice(['Invoice', 'Booking', 'Inventory', 'Chat', 'Analytics', 'Payments'])} "
        f"platform: {rng.choice(skills)}-based service handling "
        f"{rng.randint(5, 500)}k requests per day.",
        "",
        "EDUCATION",
        f"B.Tech, Computer Science - {rng.choice(COLLEGES)} ({end_year - rng.randint(0, 1)})",
    ]
    return f"{i:03d}_{first}_{last}".replace("'", "") + ".pdf", "\n".join(lines)


def to_pdf(text: str) -> bytes:
    pdf = FPDF()
    pdf.set_auto_page_break(True, margin=15)
    pdf.add_page()
    first, *rest = text.splitlines()
    pdf.set_font("Helvetica", "B", 18)
    pdf.cell(0, 10, _ascii(first), new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", size=10)
    for line in rest:
        if line.isupper() and line:
            pdf.ln(2)
            pdf.set_font("Helvetica", "B", 11)
            pdf.cell(0, 6, _ascii(line), new_x="LMARGIN", new_y="NEXT")
            pdf.set_font("Helvetica", size=10)
        else:
            pdf.multi_cell(0, 5, _ascii(line) or " ", new_x="LMARGIN", new_y="NEXT")
    return bytes(pdf.output())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=100)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--top-n", type=int, default=10)
    ap.add_argument("--load", action="store_true",
                    help="Create the job in the app database and score all resumes.")
    args = ap.parse_args()

    rng = random.Random(args.seed)
    (OUT / "resumes").mkdir(parents=True, exist_ok=True)
    (OUT / "job_description.txt").write_text(JD, encoding="utf-8")
    files = []
    for i in range(1, args.count + 1):
        fname, text = make_resume(rng, i)
        data = to_pdf(text)
        (OUT / "resumes" / fname).write_bytes(data)
        files.append((fname, data))
    print(f"Wrote {OUT / 'job_description.txt'} and {len(files)} resumes in {OUT / 'resumes'}")

    if args.load:
        from core import db, pipeline

        job_id = db.create_job(JOB_TITLE, JD.strip(), args.top_n)

        def progress(done, total, name):
            if done % 10 == 0 or done == total:
                print(f"  scored {done}/{total}")

        result = pipeline.process_resumes(job_id, files, progress)
        print(f"Job #{job_id} '{JOB_TITLE}': scored {result['scored']}, "
              f"failed {len(result['failed'])}, skipped {len(result['skipped'])}")
        for name, err in result["failed"]:
            print(f"  ! {name}: {err}")


if __name__ == "__main__":
    main()
