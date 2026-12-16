"""Retain the source label. Normalize only explicitly named places."""

import re

CITIES = (
    "Bengaluru Bangalore Mumbai Hyderabad Chennai Pune Delhi Gurugram Gurgaon Noida Kolkata Ahmedabad Jaipur Kochi Indore Mysuru Coimbatore Chandigarh Nagpur".split()
    + ["New Delhi", "Navi Mumbai", "Thiruvananthapuram"]
)
COUNTRIES = [
    "India",
    "United States",
    "United Kingdom",
    "Germany",
    "Canada",
    "France",
    "Singapore",
    "Australia",
    "Japan",
    "Netherlands",
    "Spain",
    "Poland",
    "Ireland",
    "Brazil",
    "Mexico",
    "Portugal",
    "Sweden",
]


def one(label, names):
    matches = [
        n
        for n in names
        if re.search(r"(?<!\w)" + re.escape(n) + r"(?!\w)", label, re.I)
    ]
    matches = [n for n in matches if not any(n != m and n in m for m in matches)]
    return matches[0] if len(matches) == 1 else None


def places(label):
    label = label or ""
    city = one(label, CITIES)
    country = one(label, COUNTRIES)
    return {"Bangalore": "Bengaluru", "Gurgaon": "Gurugram"}.get(city, city), country
