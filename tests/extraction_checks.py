"""Generate labelled CVs in memory. No uploaded documents required."""

import io, os, unittest
from docx import Document
from pilot.profile_app import extract
from api.extraction import review


def fixture(index):
    from reportlab.pdfgen.canvas import Canvas

    stream = io.BytesIO()
    year = str(2026 + index % 6)
    degree = [
        "B.Tech Computer Science",
        "B.Tech Mechanical Engineering",
        "B.Tech Civil Engineering",
    ][index % 3]
    skill = ["Python", "Java", "Go", "SQL", "React"][index % 5]
    expected = dict(
        education=degree,
        skills=skill,
        year=year,
        projects=f"Map service {index}",
        experience=f"Data intern {index}",
    )
    sections = [
        ["Education", degree],
        ["Experience", expected["experience"]],
        ["Projects", expected["projects"]],
        ["Skills", skill],
    ]
    offset = index % 4
    lines = [
        f"Candidate {index}",
        ["Graduation: ", "Class of ", "Passing year: "][index % 3] + year,
    ] + sum(sections[offset:] + sections[:offset], [])
    kind = ["txt", "docx", "pdf"][index // 10]
    if kind == "txt":
        return kind, "\n".join(lines).encode(), expected
    if kind == "docx":
        doc = Document()
        for line in lines:
            doc.add_paragraph(line)
        doc.save(stream)
    else:
        pdf = Canvas(stream)
        for i, line in enumerate(lines):
            pdf.drawString(60, 780 - i * 23, line)
        pdf.save()
    return kind, stream.getvalue(), expected


class Extraction(unittest.TestCase):
    def test_fixtures(self):
        hits = 0
        for i in range(30):
            kind, raw, expected = fixture(i)
            result = review(extract("cv." + kind, raw))
            self.assertFalse(result.confirmed)
            hits += sum(result.fields.get(k) == v for k, v in expected.items())
        print(f"CV exact fields {hits}/150")
        self.assertGreaterEqual(hits, 135)

    @unittest.skipUnless(os.getenv("CAREER_TESSDATA"), "needs Tesseract data")
    def test_scan(self):
        from PIL import Image, ImageDraw, ImageFont

        image = Image.new("RGB", (1200, 800), "white")
        ImageDraw.Draw(image).text(
            (60, 60),
            "Education\nGraduation: 2028\nSkills\nPython",
            fill="black",
            font=ImageFont.load_default(size=56),
        )
        raw = io.BytesIO()
        image.save(raw, format="PDF")
        self.assertIn("Python", extract("scan.pdf", raw.getvalue()))
