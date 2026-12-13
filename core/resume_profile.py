"""Reviewable CV suggestions from local document text. Keep original lines as evidence."""

import re

GROUPS = {
    "Identity and education": {
        "name": "Full name",
        "college": "College or university",
        "degree": "Degree and discipline",
        "year": "Graduation year",
        "study_year": "Current year of study",
        "college_tier": "College tier (optional)",
        "branch": "Academic branch",
        "graduation_month": "Expected graduation month (1–12)",
        "cgpa": "CGPA out of 10 (optional)",
        "backlogs": "Active backlogs (optional)",
        "education": "Education history",
        "email": "CV email",
        "phone": "CV phone",
        "links": "Portfolio and profile links",
    },
    "Experience and evidence": {
        "summary": "Career summary",
        "skills": "Technical and professional skills",
        "languages": "Spoken languages",
        "projects": "Projects",
        "experience": "Work and internship experience",
        "certifications": "Certifications",
        "achievements": "Achievements and awards",
        "other": "Additional CV details",
        "experience_years": "Completed experience in years (optional)",
    },
    "Search preferences": {
        "roles": "Preferred roles",
        "locations": "Preferred locations",
        "work_mode": "Work arrangement",
        "availability": "Availability / start date",
        "compensation": "Stipend or salary expectations",
        "location_preference": "Location preference",
        "work_authorization": "Countries authorized to work in",
        "role_preference": "Explore related role families",
    },
}
FIELDS = {k: v for group in GROUPS.values() for k, v in group.items()}
CHOICES = {
    "study_year": {
        "": "Unspecified",
        **{str(i): f"Year {i}" for i in range(1, 7)},
        "final": "Final year",
        "penultimate": "Penultimate year",
        "graduated": "Already graduated",
    },
    "college_tier": {"": "Unspecified", **{str(i): f"Tier {i}" for i in range(1, 4)}},
    "location_preference": {
        "": "Strict (selected locations)",
        "strict": "Strict (selected locations)",
        "flexible": "Flexible",
    },
    "role_preference": {
        "": "Focused role families",
        "focused": "Focused role families",
        "flexible": "Explore adjacent roles",
    },
}
MULTILINE = {
    "education",
    "links",
    "summary",
    "skills",
    "languages",
    "projects",
    "experience",
    "certifications",
    "achievements",
    "other",
}
ALIASES = {
    "education": (
        "education",
        "academic background",
        "academic qualifications",
        "educational qualifications",
        "academics",
    ),
    "skills": (
        "skills",
        "technical skills",
        "core skills",
        "technologies",
        "programming languages",
        "technical competencies",
        "tools and technologies",
        "soft skills",
    ),
    "projects": (
        "projects",
        "academic projects",
        "personal projects",
        "selected projects",
        "key projects",
        "technical projects",
    ),
    "experience": (
        "experience",
        "work experience",
        "professional experience",
        "internships",
        "internship experience",
        "employment history",
        "research experience",
    ),
    "summary": (
        "summary",
        "professional summary",
        "profile",
        "objective",
        "career objective",
        "about me",
    ),
    "languages": (
        "languages",
        "languages known",
        "spoken languages",
        "language proficiency",
    ),
    "certifications": (
        "certifications",
        "certificates",
        "licenses and certifications",
        "courses and certifications",
    ),
    "achievements": (
        "awards",
        "achievements",
        "awards and honors",
        "honors and awards",
        "awards and achievements",
    ),
    "other": (
        "publications",
        "volunteering",
        "leadership",
        "interests",
        "activities",
        "coursework",
        "extracurricular activities",
    ),
}
SECTION = {h: k for k, headings in ALIASES.items() for h in headings}
TECH = (
    "Python",
    "Java",
    "SQL",
    "JavaScript",
    "TypeScript",
    "Go",
    "C++",
    "Excel",
    "React",
    "Git",
    "Rust",
    "Kotlin",
    "Swift",
    "C#",
    "Docker",
    "Kubernetes",
    "PostgreSQL",
    "MongoDB",
    "AWS",
    "Linux",
    "PyTorch",
    "MATLAB",
    "AutoCAD",
    "SolidWorks",
    "PCB",
    "Arduino",
    "Figma",
    "Photoshop",
    "Power BI",
    "Tableau",
    "Financial Modeling",
    "Accounting",
    "Market Research",
    "SEO",
    "Content Marketing",
)
EMAIL = re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}")
LINK = re.compile(r"(?:https?://|www\.|(?:github|linkedin)\.com/)[^\s<>|]+", re.I)
DEGREE = re.compile(
    r"\b(?:b\.?\s?tech|m\.?\s?tech|b\.?\s?sc|m\.?\s?sc|bachelor|master|b\.?\s?e\.(?=\s)|mba|bca|mca)\b",
    re.I,
)
SCHOOL = re.compile(r"\b(?:university|college|institute|IIT|NIT|IIIT)\b", re.I)
NAME = re.compile(r"[^\W\d_][\w.'’\-]*(?:\s+[^\W\d_][\w.'’\-]*){1,4}", re.UNICODE)
COHORT = re.compile(
    r"\b(?:expected(?:\s+graduation)?|graduat(?:ion(?:\s+year)?|ing)|class\s+of|passing\s+year|batch\s+of)\s*(?:in\s+)?[:\-]?\s*(?:[a-z]+[ ,]+)?(20\d{2})\b",
    re.I,
)


def unique(lines):
    return list(dict.fromkeys(x for x in lines if x))


def repair_spacing(text):
    """Undo tracking in lines dominated by isolated glyphs. Keep ordinary prose intact."""
    repaired = []
    for line in text.splitlines():
        tokens = line.split()
        isolated = sum(len(token) == 1 for token in tokens)
        if isolated >= 4 and isolated / len(tokens) >= 0.85:
            words = re.split(r"[ \t]{2,}", line.strip())
            line = " ".join(word.replace(" ", "") for word in words)
        repaired.append(line)
    return "\n".join(repaired)


def suggestions(text):
    text = repair_spacing(text)
    if not text.strip():
        return {}
    sections = {}
    header = []
    active = None
    for line in map(str.strip, text.splitlines()):
        if not line:
            continue
        heading, sep, tail = line.partition(":")
        key = SECTION.get(heading.strip().casefold())
        if (
            key == "languages"
            and heading.strip().casefold() == "languages"
            and tail.strip()
        ):
            if any(
                re.search(r"(?<!\w)" + re.escape(skill) + r"(?!\w)", tail, re.I)
                for skill in TECH
            ):
                key = "skills"
        if key:
            active = key
            sections.setdefault(key, [])
            if key == "other":
                sections[key].append(heading.strip())
            if sep and tail.strip():
                sections[key].append(tail.strip())
        elif sep and re.fullmatch(
            r"(?:graduation(?: year| date)?|expected graduation|passing year|batch|class of|current (?:study |academic )?year|year of study|cgpa|gpa|backlogs|email|phone|mobile|college|university|degree|branch)",
            heading.strip(),
            re.I,
        ):
            header.append(line)
            active = None
        elif active:
            sections[active].append(line)
        else:
            header.append(line)

    fields = {key: "\n".join(lines) for key, lines in sections.items() if lines}
    if header:
        candidate = re.sub(r"^name\s*:\s*", "", header[0], flags=re.I)
        if (
            NAME.fullmatch(candidate)
            and candidate.casefold() not in {"curriculum vitae", "professional resume"}
            and not DEGREE.search(candidate)
            and not re.search(
                r"\b(and|with|engineer|developer|student)\b", candidate, re.I
            )
        ):
            fields["name"] = candidate
        fields["other"] = "\n".join(
            unique(
                [x for x in header if x != fields.get("name")]
                + sections.get("other", [])
            )
        )
    emails = EMAIL.findall(text)
    if emails:
        fields["email"] = emails[0]
    phone = re.search(
        r"(?:\b(?:phone|mobile|tel(?:ephone)?)\s*[:.]?\s*|(?=\+\d))([+\d][\d ()-]{7,22}\d)",
        text,
        re.I,
    )
    if phone and 8 <= len(re.sub(r"\D", "", phone[1])) <= 15:
        fields["phone"] = phone[1]
    links = unique(u.rstrip(".,;)") for u in LINK.findall(text))
    if links:
        fields["links"] = "\n".join(links)

    education = sections.get("education", [])
    relevant = education or header
    for field, pattern in (("college", SCHOOL), ("degree", DEGREE)):
        for line in relevant:
            candidates = re.split(r"\s*[|;]\s*|\s+[-–—]\s+(?!\d)", line)
            value = next((part for part in candidates if pattern.search(part)), None)
            if value:
                fields[field] = value
                break
    years = set(COHORT.findall(text))
    if not years:
        # Only attach an unlabelled date range to a degree on the same line.
        for line in education:
            if DEGREE.search(line):
                years.update(re.findall(r"\b20\d\d\s*[-–—]\s*(20\d\d)\b", line))
    if len(years) == 1:
        fields["year"] = years.pop()
    explicit = re.search(
        r"\b(?:year of study|current (?:study |academic )?year)\s*:\s*(?:year\s*)?([1-6])\b",
        text,
        re.I,
    )
    if explicit:
        fields["study_year"] = explicit[1]
    cgpa = re.search(
        r"\bCGPA\s*:\s*(\d+(?:\.\d+)?)\s*(?:/\s*10|out of 10)\b", text, re.I
    )
    if cgpa and 0 <= float(cgpa[1]) <= 10:
        fields["cgpa"] = cgpa[1]
    backlogs = re.search(r"\b(?:active )?backlogs\s*:\s*(\d+)\b", text, re.I)
    if backlogs:
        fields["backlogs"] = backlogs[1]

    if sections.get("skills"):
        categorized = re.sub(
            r"(?im)^\s*(?:frameworks|libraries|databases|tools|cloud|languages|platforms|technologies)\s*:\s*",
            "",
            fields["skills"],
        )
        pieces = re.split(r"[,;|•\n]+", categorized)
        fields["skills"] = ", ".join(
            unique(
                p.strip(" \t-*")
                for p in pieces
                if not COHORT.search(p)
                and not re.match(
                    r"^(?:graduation|graduating|passing year|batch of)\b", p, re.I
                )
            )
        )
    else:
        fields["skills"] = ", ".join(
            s
            for s in TECH
            if re.search(r"(?<!\w)" + re.escape(s) + r"(?!\w)", text, re.I)
        )
    return {k: v for k, v in fields.items() if v}
