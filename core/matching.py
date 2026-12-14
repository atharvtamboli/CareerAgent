"""Evidence-based ranking using public posting text and confirmed profile fields."""

import re
import hashlib
from functools import lru_cache
from datetime import date
import os
from pathlib import Path


def model_path():
    return os.environ.get("CAREER_EMBEDDING_MODEL") or (
        str(Path(__file__).resolve().parents[1] / "models" / "all-MiniLM-L6-v2")
        if (
            Path(__file__).resolve().parents[1]
            / "models"
            / "all-MiniLM-L6-v2"
            / "modules.json"
        ).is_file()
        else None
    )


# Parse only dates anchored to graduation language. Posting years and start dates
# elsewhere in a listing are not evidence about the student's cohort.
_PERIOD = r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|jul(?:y)?|aug(?:ust)?|sep(?:tember)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?|spring|summer|autumn|fall|winter|early|late)"
_MONTHS = {
    m: i
    for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)
}
_DATE = rf"(?:{_PERIOD} +)?20\d{{2}}"
_DATES = (
    rf"{_DATE}(?:\s*(?:[-\u2013\u2014/]|,? or |,? and | to | through |, )\s*{_DATE})*"
)
_COHORT = re.compile(
    rf"\b(?:graduating|graduate in|graduation(?: year| date)?|year of graduation|class of|batch(?:es)?(?: of)?|passing out(?: date)?)"
    rf"\s*(?:must be|is|:)?\s*(?P<bound>in|of|between|from|after|before|by|on or before|on or after)?\s*"
    rf"(?P<dates>{_DATES})(?P<tail> or (?:earlier|before|later|after|onward)s?)?\b",
    re.I,
)
_POSTFIX_COHORT = re.compile(
    rf"\b(?P<dates>{_DATES})\s+(?:graduating\s+)?(?:batches|batch|graduates?|pass[- ]?outs?)\b",
    re.I,
)
_YEAR_NAMES = {
    "first": 1,
    "1st": 1,
    "second": 2,
    "2nd": 2,
    "third": 3,
    "3rd": 3,
    "fourth": 4,
    "4th": 4,
    "fifth": 5,
    "5th": 5,
    "sixth": 6,
    "6th": 6,
    "final": "final",
    "penultimate": "penultimate",
}
_ORDINAL = "|".join(_YEAR_NAMES)
_STAGE = re.compile(
    rf"\b(?P<first>{_ORDINAL})(?:[- ]year)?(?:\s*(?:or|and|/|to)\s*(?P<second>{_ORDINAL}))?"
    rf"[- ]year\b(?P<plus>\s*(?:onwards?|and (?:above|beyond)|or (?:higher|above|later)))?",
    re.I,
)
_NUMBERED_STAGE = re.compile(
    r"\b(?:study |academic )?year\s+(?P<number>[1-6])\b"
    r"(?P<plus>\s*(?:onwards?|and (?:above|beyond)|or (?:higher|above|later)))?",
    re.I,
)
_TIER = re.compile(
    r"\btier[- ]*(?P<tiers>(?:iii|ii|i|[123])(?:(?:\s*(?:/|or|and|,|-)\s*)(?:tier[- ]*)?(?:iii|ii|i|[123]))*)"
    r"\s+(?:engineering\s+)?(?:colleges?|universit(?:y|ies)|institut(?:es?|ions?))\b",
    re.I,
)
_TIER_VALUES = {"i": "1", "ii": "2", "iii": "3", "1": "1", "2": "2", "3": "3"}
_REVIEW = "Academic detail to verify: "


def needs_academic_review(notes):
    return any(note.startswith(_REVIEW) for note in notes)


def requirement_evidence(job, conflicts, notes):
    revision = hashlib.sha256(
        (job["title"] + "\n" + job["description"]).encode()
    ).hexdigest()
    results = []
    for note in conflicts + notes:
        state = (
            "conflict"
            if note in conflicts
            else "unknown"
            if note.startswith(_REVIEW)
            else "preferred"
            if note.startswith("Employer preference:")
            else "met"
        )
        evidence = note.partition(": ")[2] or note
        identifier = hashlib.sha256((revision + evidence).encode()).hexdigest()[:16]
        results.append(
            {"id": identifier, "state": state, "evidence": evidence, "message": note}
        )
    return results


def _optional(text, match):
    before = text[: match.start()].rsplit(".", 1)[-1][-100:]
    after = text[match.end() :].split(".", 1)[0][:65]
    return bool(
        re.search(
            r"\b(?:prefer(?:red|ably|ence)?|ideally|desirable|nice to have|bonus)\b[^;:]{0,60}$",
            before,
            re.I,
        )
        or re.match(
            r"(?: students?| candidates?| graduates?| applicants?| colleges?)?\s*(?:are |is |,? but )?(?:preferred|desirable|a plus|optional|not required)",
            after,
            re.I,
        )
    )


def _cohort_match(match, year, month=None):
    if not year:
        return None
    dates = match["dates"].lower()
    years = [int(y) for y in re.findall(r"20\d{2}", dates)]
    bound, tail = (
        (match.groupdict().get("bound") or "").lower(),
        (match.groupdict().get("tail") or "").lower(),
    )
    partial = bool(re.search(_PERIOD, dates, re.I))
    dated = [
        (int(y), _MONTHS.get(period[:3]))
        for period, y in re.findall(rf"({_PERIOD}) +(20\d{{2}})", dates, re.I)
    ]
    lower = bound in ("after", "on or after") or tail in (
        " or later",
        " or after",
        " or onward",
        " or onwards",
    )
    upper = bound in ("before", "by", "on or before") or tail in (
        " or earlier",
        " or before",
    )
    if lower or upper:
        if year != years[0]:
            return year > years[0] if lower else year < years[0]
        if partial:
            if not month or not dated[0][1]:
                return None
            threshold = dated[0][1]
            if lower:
                return month > threshold if bound == "after" else month >= threshold
            return month < threshold if bound == "before" else month <= threshold
        return bound not in ("after", "before")
    is_range = bound == "between" or bool(
        re.search(r"[-\u2013\u2014]| to | through ", dates)
    )
    if is_range:
        if year < years[0] or year > years[-1]:
            return False
        if not partial or years[0] < year < years[-1]:
            return True
        endpoints = list(
            re.finditer(rf"(?:(?P<period>{_PERIOD}) +)?(?P<year>20\d{{2}})", dates)
        )
        for endpoint, lower_end in ((endpoints[0], True), (endpoints[-1], False)):
            if year == int(endpoint["year"]) and endpoint["period"]:
                edge = _MONTHS.get(endpoint["period"][:3])
                if not edge or not month:
                    return None
                if (lower_end and month < edge) or (not lower_end and month > edge):
                    return False
        return True
    if year not in years:
        return False
    periods = [m for y, m in dated if y == year]
    if len(periods) < years.count(year):
        return True
    if month and month in periods:
        return True
    return False if month and all(periods) else None


def eligibility(job, fields):
    """Return (conflicts, notes). Unresolved academic gates are marked for review."""
    conflicts, notes = [], []
    year_value = fields.get("year", "").strip()
    year = int(year_value) if re.fullmatch(r"20\d{2}", year_value) else None
    month_value = fields.get("graduation_month", "")
    month = (
        int(month_value)
        if month_value.isdigit() and 1 <= int(month_value) <= 12
        else None
    )
    stage = str(fields.get("study_year", "")).strip().lower()
    stage = int(stage) if stage in ("1", "2", "3", "4", "5", "6") else stage
    tier = _TIER_VALUES.get(
        re.sub(r"^tier[- ]*", "", fields.get("college_tier", "").strip().lower())
    )
    college = fields.get("college", "").lower()
    for full_text in (
        job["title"] if "title" in job.keys() else "",
        job["description"],
    ):
        for text in re.split(r"[\n;]|(?<=[.!?])\s+", full_text):

            def check(match, result, alternative=False):
                evidence = match.group().strip()
                if _optional(text, match):
                    notes.append("Employer preference: " + evidence)
                elif result is True:
                    notes.append("Matches employer criterion: " + evidence)
                elif result is None or alternative:
                    notes.append(_REVIEW + evidence)
                else:
                    conflicts.append("Outside employer criterion: " + evidence)

            cohorts = [*_COHORT.finditer(text), *_POSTFIX_COHORT.finditer(text)]
            for match in cohorts:
                alternative = bool(
                    re.search(
                        r"experienced candidates.{0,35}(?:as well as|or)", text, re.I
                    )
                )
                check(match, _cohort_match(match, year, month), alternative)
            for match in (*_STAGE.finditer(text), *_NUMBERED_STAGE.finditer(text)):
                # "fourth year of operation" or "final year project" is not a gate.
                if re.match(
                    r"\s+(?:of (?:operations?|business)|passed|completed|projects?\b)",
                    text[match.end() :],
                    re.I,
                ):
                    continue
                if match.re is _NUMBERED_STAGE:
                    choices = [int(match["number"])]
                else:
                    choices = [
                        _YEAR_NAMES[v.lower()]
                        for v in (match["first"], match["second"])
                        if v
                    ]
                result = None
                if stage == "graduated":
                    result = False
                elif stage in choices:
                    result = True
                elif (
                    isinstance(stage, int)
                    and isinstance(choices[-1], int)
                    and match["plus"]
                    and stage >= choices[-1]
                ):
                    result = True
                elif isinstance(stage, int) and all(
                    isinstance(v, int) for v in choices
                ):
                    minimum = match["plus"] or re.search(
                        r"at least (?:in )?$", text[: match.start()], re.I
                    )
                    result = stage >= choices[0] if minimum else stage in choices
                elif stage in ("final", "penultimate") and all(
                    isinstance(v, str) for v in choices
                ):
                    result = False
                elif (
                    not stage
                    and "final" in choices
                    and any(
                        0 <= m.start() - match.end() < 5
                        and _cohort_match(m, year) is True
                        for m in cohorts
                    )
                ):
                    # Employer defines its final-year intake by graduating cohort.
                    result = True
                alternative = bool(
                    re.search(r"\bor\b", text[match.end() : match.end() + 75], re.I)
                )
                check(match, result, alternative)
            for match in _TIER.finditer(text):
                allowed = {
                    _TIER_VALUES[v]
                    for v in re.findall(
                        r"\b(?:iii|ii|i|[123])\b", match["tiers"].lower()
                    )
                }
                check(match, tier in allowed if tier else None)
            for match in re.finditer(
                r"\b(?:from\s+)?(?:IITs?|NITs?|IIITs?)(?:\s*(?:/|,|or|and)\s*(?:IITs?|NITs?|IIITs?))*\s+only\b",
                text,
                re.I,
            ):
                allowed = {
                    v.lower().rstrip("s")
                    for v in re.findall(
                        r"\b(?:IITs?|NITs?|IIITs?)\b", match.group(), re.I
                    )
                }
                named = college.replace(
                    "indian institute of technology", "iit"
                ).replace("national institute of technology", "nit")
                named = re.sub(
                    r"(?:indian|international) institute of information technology",
                    "iiit",
                    named,
                )
                check(
                    match,
                    bool(set(re.findall(r"\b(?:iit|nit|iiit)\b", named)) & allowed)
                    if college
                    else None,
                )
            for match in re.finditer(
                r"\b(?:must (?:have |already )+(?:graduated|completed (?:their |a |the )?(?:degree|bachelor.s degree))|(?:recent |fresh )?graduates? only|(?:only (?:recent |fresh )?graduates?)|(?:fourth|4th)[- ]year (?:passed|completed))\b",
                text,
                re.I,
            ):
                result = (
                    True
                    if stage == "graduated"
                    else False
                    if stage or (year and year > date.today().year)
                    else None
                )
                check(match, result)
            for match in re.finditer(
                r"\b(?:minimum(?: of)?|at least)\s+(\d+)\+?\s+years?\s+of\s+experience",
                text,
                re.I,
            ):
                value = fields.get("experience_years", "")
                check(
                    match,
                    float(value) >= int(match[1])
                    if re.fullmatch(r"\d+(?:\.\d+)?", value)
                    else None,
                )
            for match in re.finditer(
                r"\b(?:must have|requires?|required experience(?: of)?)[ :]\s*(\d+(?:\.\d+)?)\+?\s+years?\s+(?:of\s+)?(?:professional\s+|relevant\s+)?experience\b",
                text,
                re.I,
            ):
                value = fields.get("experience_years", "")
                check(
                    match,
                    float(value) >= float(match[1])
                    if re.fullmatch(r"\d+(?:\.\d+)?", value)
                    else None,
                )
            for match in re.finditer(
                r"^\s*(\d+)(?:\s*[-\u2013]\s*\d+)?\+?\s+years?\s+of\s+experience\b",
                text,
                re.I,
            ):
                value = fields.get("experience_years", "")
                check(
                    match,
                    float(value) >= int(match[1])
                    if re.fullmatch(r"\d+(?:\.\d+)?", value)
                    else None,
                )
            for match in re.finditer(
                r"\b(?:minimum(?: of)?|at least)\s+(?:CGPA|GPA)\s*(?:of\s*)?(\d+(?:\.\d+)?)\s*(?:/\s*10)?",
                text,
                re.I,
            ):
                value = fields.get("cgpa", "")
                # An unspecified grading scale cannot establish a conflict.
                check(
                    match,
                    float(value) >= float(match[1])
                    if "/10" in match[0].replace(" ", "")
                    and re.fullmatch(r"\d+(?:\.\d+)?", value)
                    else None,
                )
            for match in re.finditer(
                r"\b(?:no|zero)\s+(?:active\s+)?backlogs?\b", text, re.I
            ):
                value = fields.get("backlogs", "")
                check(match, int(value) == 0 if value.isdigit() else None)
            for match in re.finditer(
                r"\b(?:CGPA|GPA)\s+of\s+at least\s+(\d+(?:\.\d+)?)\s*(?:/\s*10|out of 10)?|\bminimum\s+(\d+(?:\.\d+)?)\s+(?:CGPA|GPA)\b",
                text,
                re.I,
            ):
                value = fields.get("cgpa", "")
                scale = bool(re.search(r"/\s*10|out of 10", match.group(), re.I))
                threshold = float(match[1] or match[2])
                check(
                    match,
                    float(value) >= threshold
                    if scale and re.fullmatch(r"\d+(?:\.\d+)?", value)
                    else None,
                )
            for match in re.finditer(
                r"\b(?:must be|are required to be)\s+(?:a\s+)?citizen\s+of\s+(?:the\s+)?(?:United States|India|Canada|United Kingdom|Australia)\b",
                text,
                re.I,
            ):
                check(match, None)
            for match in re.finditer(
                r"\b(?:B\.?\s?Tech|B\.?\s?E\.?|bachelor.s degree|degree)\s+completed\s+in\s+(20\d{2})\s+(?:is\s+)?(?:mandatory|required)\b",
                text,
                re.I,
            ):
                check(
                    match,
                    year == int(match[1]) and stage == "graduated"
                    if year and stage
                    else None,
                )
            for match in re.finditer(
                r"\b(?:must be|are required to be)\s+(?:legally\s+)?authorized to work in\s+(India|the United States|USA|UK|Canada)\b",
                text,
                re.I,
            ):
                value = fields.get("work_authorization", "").casefold()
                check(match, True if match[1].casefold() in value else None)
            for match in re.finditer(
                r"\b(?:only|must be in)\s+(?:students? (?:from|in)\s+)?(computer science|electrical engineering|mechanical engineering|civil engineering|electronics engineering)\b",
                text,
                re.I,
            ):
                branch = fields.get("branch", "").casefold()
                check(
                    match,
                    match[1].casefold() in branch
                    if branch and not re.search(r"\bor\b", text[match.end() :], re.I)
                    else None,
                )
            for match in re.finditer(
                r"\b(?:degree|diploma)\s+in\s+([^.;\n]{3,130})", text, re.I
            ):
                criterion = match[1].casefold()
                disciplines = re.findall(
                    r"computer science|electrical|mechanical|electronics|civil engineering|mechatronics|robotics|architecture|interior design|accounting|finance|marketing|business administration|statistics|mathematics",
                    criterion,
                )
                if not disciplines:
                    continue
                education = (
                    fields.get("branch", "") + " " + fields.get("degree", "")
                ).casefold()
                supported = any(d in education for d in disciplines)
                explicit_only = (
                    bool(re.search(r"\bonly\b", text, re.I))
                    and "related" not in criterion
                )
                check(
                    match,
                    True
                    if supported
                    else False
                    if education.strip() and explicit_only
                    else None,
                )
    if "title" in job.keys() and re.search(
        r"\b(?:new[- ]grad(?:uate)?|recent graduates?)\b", job["title"], re.I
    ):
        if stage != "graduated" and not any(
            pattern.search(job["description"] + " " + job["title"])
            for pattern in (_COHORT, _POSTFIX_COHORT)
        ):
            notes.append(
                _REVIEW
                + "New graduate role. Confirm graduation and start-date requirements."
            )
    return list(dict.fromkeys(conflicts)), list(dict.fromkeys(notes))


@lru_cache(maxsize=1)
def semantic_model():
    path = model_path()
    if not path:
        return None
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(path, local_files_only=True)


def semantic_scores(rows, fields):
    if not model_path() or not rows:
        return {}
    try:
        model = semantic_model()
    except (ImportError, OSError, ValueError):
        return {}
    profile = " ".join(
        fields.get(key, "") for key in ("roles", "skills", "degree", "projects")
    ).strip()
    if not profile:
        return {}
    passages = [job["title"] + "\n" + job["description"][:4000] for job in rows]
    vectors = model.encode(passages, normalize_embeddings=True, show_progress_bar=False)
    student = model.encode(profile, normalize_embeddings=True, show_progress_bar=False)
    return {
        (job["company"], job["id"]): float(score)
        for job, score in zip(rows, vectors @ student)
    }


def tokens(text):
    text = re.sub(r"\bsde\b", "software engineer", text.casefold())
    text = re.sub(r"\bengineering\b", "engineer", text)
    return set(re.findall(r"[a-z0-9+#]+", text))


@lru_cache(maxsize=4096)
def public_tokens(title, description):
    return frozenset(tokens(title + " " + description))


ROLE_FAMILIES = {
    "software": r"\b(?:software|sde|backend|back.end|frontend|front.end|full.stack|web developer|devops|qa|quality assurance)\b",
    "data": r"\b(?:data|analytics|machine learning|ai research(?:er)?|ai evaluations?|gen ai|artificial intelligence|business intelligence)\b",
    "core": r"\b(?:electrical|electronics|mechanical|civil|hardware|robotics|mechatronics|embedded|manufacturing)\b",
    "marketing": r"\b(?:marketing|branding|brand|creative|advertising|communications)\b",
    "design": r"\b(?:design|ux|ui|architecture)\b",
    "finance": r"\b(?:finance|financial|accounting|investment)\b",
    "product": r"\b(?:product management|product manager|product analyst)\b",
    "business": r"\b(?:business|operations|strategy|sales|customer success|people operations|hr|inventory management)\b",
    "security": r"\b(?:security|cybersecurity)\b",
}


def families(text):
    return {
        family
        for family, pattern in ROLE_FAMILIES.items()
        if re.search(pattern, text, re.I)
    }


SPECIALTIES = {
    "civil": r"\b(?:civil engineering|civil engineer|structural engineer|construction engineer)\b",
    "mechanical": r"\b(?:mechanical engineering|mechanical engineer|mechanical design|hardware|robotics|mechatronics)\b",
    "electrical": r"\b(?:electrical|electronics|embedded|PCB|circuit design|hardware|robotics|mechatronics)\b",
    "robotics": r"\b(?:robotics|mechatronics|hardware)\b",
    "backend": r"\b(?:backend|back.end)\b",
    "frontend": r"\b(?:frontend|front.end)\b",
    "analytics": r"\b(?:analytics|data analyst|business intelligence|data engineer)\b",
    "ml": r"\b(?:machine learning|ai research(?:er)?|ai evaluations?|gen ai|artificial intelligence)\b",
    "hr": r"\b(?:hr|people operations|talent acquisition)\b",
    "strategy": r"\b(?:business strategy|strategy|business intern)\b",
    "operations": r"\b(?:operations management|inventory management|customer operations|revenue.{0,4}operations)\b",
}


def specialties(text):
    return {
        name for name, pattern in SPECIALTIES.items() if re.search(pattern, text, re.I)
    }


def canonical(url):
    from urllib.parse import urlsplit, parse_qsl, urlencode

    try:
        parts = urlsplit(url)
        params = sorted(
            (k, v)
            for k, v in parse_qsl(parts.query, keep_blank_values=True)
            if not k.lower().startswith("utm_")
            and k.lower() not in {"gh_src", "gclid", "fbclid"}
        )
        return (
            parts.netloc.casefold(),
            parts.path.rstrip("/"),
            urlencode(params),
            parts.fragment,
        )
    except ValueError:
        return url


def rank_jobs(
    rows,
    fields,
    query,
    personalized,
    *,
    use_semantics=True,
    bucket="recommended",
    lexical_rank=None,
    vector_path=None,
    owner=None,
    profile_path=None,
):
    if not personalized:
        found = []
        seen = set()
        words = query.casefold().split()
        for job in rows:
            if words and not all(
                word
                in " ".join(
                    job[k] for k in ("title", "description", "company", "location")
                ).casefold()
                for word in words
            ):
                continue
            key = (
                canonical(job["url"])
                if "url" in job.keys() and job["url"]
                else (job["company"], job["id"])
            )
            if key not in seen:
                seen.add(key)
                found.append((job, [], False))
        return found
    skills = [
        s.strip() for s in re.split(r"[,;\n]", fields.get("skills", "")) if s.strip()
    ]
    role = fields.get("roles", "")
    locations = [
        s.strip().casefold()
        for s in fields.get("locations", "").split(",")
        if s.strip()
    ]
    role_choices = [choice for choice in re.split(r"[,;\n]", role) if choice.strip()]
    internship = bool(role_choices) and all(
        re.search(r"\bintern(?:ship)?s?\b", choice, re.I) for choice in role_choices
    )
    focused = fields.get("role_preference", "focused") != "flexible"
    india_cities = {
        "bengaluru",
        "bangalore",
        "chennai",
        "hyderabad",
        "pune",
        "mumbai",
        "gurgaon",
        "gurugram",
        "noida",
        "delhi",
        "kolkata",
        "ahmedabad",
    }
    role_terms = tokens(role) - {"intern", "internship", "a", "the", "and"}
    wanted_families = families(role)
    wanted_specialties = specialties(role)
    lexical_rank = lexical_rank or {}
    if personalized and vector_path:
        from pilot.retrieval import lexical_scores

        lexical_rank = lexical_scores(vector_path, fields)
    evidence_terms = tokens(fields.get("projects", "") + " " + fields.get("degree", ""))
    results = []
    semantic_candidates = []
    for job in rows:
        title = tokens(job["title"])
        location = (job["location"] + " " + job["title"]).casefold()
        if query and not all(
            word
            in " ".join(
                job[key] for key in ("title", "description", "company", "location")
            ).casefold()
            for word in query.casefold().split()
        ):
            continue
        location_match = any(
            re.search(r"(?<!\w)" + re.escape(place) + r"(?!\w)", location)
            or (place == "india" and bool(tokens(location) & india_cities))
            for place in locations
        )
        job_intern = bool(re.search(r"\bintern(?:ship)?s?\b", job["title"], re.I))
        strict_location = fields.get("location_preference", "strict") != "flexible"
        if personalized and internship and not job_intern:
            continue
        conflicts, academic_notes = (
            eligibility(job, fields) if personalized else ([], [])
        )
        if personalized and locations and strict_location and not location_match:
            conflicts = conflicts + ["Outside preferred location"]
        state = (
            "excluded"
            if conflicts
            else "review"
            if needs_academic_review(academic_notes)
            else "recommended"
        )
        if personalized and state != bucket:
            continue
        matches = [
            skill
            for skill in skills
            if re.search(
                r"(?<!\w)" + re.escape(skill) + r"(?!\w)",
                job["description"] + " " + job["title"],
                re.I,
            )
        ]
        role_overlap = role_terms & title
        job_families = families(job["title"])
        family_match = bool(wanted_families & job_families)
        job_specialties = specialties(job["title"])
        if (
            personalized
            and focused
            and "core" in wanted_families
            and "civil" in wanted_specialties
        ):
            if not wanted_specialties & job_specialties:
                continue
        if (
            personalized
            and focused
            and wanted_specialties
            and job_specialties
            and not wanted_specialties & job_specialties
        ):
            continue
        if (
            personalized
            and focused
            and wanted_families
            and job_families
            and not family_match
        ):
            continue
        relevance = len(
            evidence_terms & public_tokens(job["title"], job["description"])
        )
        score = (
            family_match,
            location_match,
            len(role_overlap),
            len(matches),
            relevance,
        )
        specific_terms = role_terms - {
            "engineer",
            "developer",
            "analyst",
            "associate",
            "junior",
            "graduate",
        }
        fts_match = bool(
            matches
            and not job_families
            and specific_terms & public_tokens(job["title"], job["description"])
            and lexical_rank.get((job["company"], job["id"]), 0) >= 1 / 160
        )
        lexical = (
            family_match
            or bool(role_overlap and not wanted_families)
            or (not role_terms and bool(matches))
            or fts_match
        )
        if not personalized or not (skills or role_terms) or lexical:
            results.append((job, matches, location_match, score))
        elif not job_families or not wanted_families or not focused:
            semantic_candidates.append((job, matches, location_match, score))
    if personalized:
        has_profile = any(
            fields.get(k) for k in ("roles", "skills", "degree", "projects")
        )
        semantic = {}
        if use_semantics and has_profile:
            candidates = [result[0] for result in results + semantic_candidates]
            if vector_path:
                from pilot.retrieval import cached_scores

                semantic = cached_scores(
                    vector_path, candidates, fields, owner, profile_path
                )
            else:
                semantic = semantic_scores(candidates, fields)
            results.extend(
                result
                for result in semantic_candidates
                if result[1]
                and semantic.get((result[0]["company"], result[0]["id"]), 0) >= 0.58
            )
        semantic_rank = {
            key: 1 / (60 + rank)
            for rank, key in enumerate(
                sorted(semantic, key=semantic.get, reverse=True)[:100], 1
            )
        }
        results.sort(
            key=lambda result: (
                result[3][0],
                result[3][1],
                result[3][2],
                result[3][3],
                lexical_rank.get((result[0]["company"], result[0]["id"]), 0)
                + semantic_rank.get((result[0]["company"], result[0]["id"]), 0),
                semantic.get((result[0]["company"], result[0]["id"]), 0.0),
                result[3][4],
            ),
            reverse=True,
        )
    seen = set()
    unique = []
    for result in results:
        job = result[0]
        key = (
            canonical(job["url"])
            if "url" in job.keys() and job["url"]
            else (job["company"], job["id"])
        )
        if key not in seen:
            seen.add(key)
            unique.append(result)
    return [result[:3] for result in unique]
