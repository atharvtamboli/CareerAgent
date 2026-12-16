import io
import os
import subprocess
from pydantic import BaseModel, Field

from core.resume_profile import suggestions
from core.sandbox import limit_child


class Review(BaseModel):
    pages_without_text: list[int] = Field(default_factory=list)
    fields: dict[str, str]
    confidence: dict[str, float]
    confirmed: bool = Field(default=False, frozen=True)


def review(text: str) -> Review:
    fields = suggestions(text)
    return Review(
        fields=fields,
        confidence={
            k: 0.9 if v.casefold() in text.casefold() else 0.6
            for k, v in fields.items()
        },
    )


def scan(raw, page):
    if not os.getenv("CAREER_TESSDATA"):
        return ""
    from PIL import Image
    from tesserocr import PyTessBaseAPI

    png = subprocess.run(
        [
            "pdftoppm",
            "-f",
            str(page),
            "-l",
            str(page),
            "-singlefile",
            "-scale-to",
            "2200",
            "-png",
            "-",
        ],
        input=raw,
        capture_output=True,
        check=True,
        timeout=8,
        preexec_fn=limit_child if os.name == "posix" else None,
    ).stdout
    with (
        PyTessBaseAPI(path=os.environ["CAREER_TESSDATA"], lang="eng") as engine,
        Image.open(io.BytesIO(png)) as image,
    ):
        engine.SetImage(image)
        return engine.GetUTF8Text()
