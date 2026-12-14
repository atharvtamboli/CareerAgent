"""Optional offline OCR for résumé PDF pages without usable text."""

import io
import math
import os
import shutil
import subprocess
from contextlib import closing
from time import monotonic
from core.sandbox import limit_child


class OCRUnavailable(ValueError):
    """A scanned page requires OCR that cannot run on this installation."""


def scanned_page_text(data, indexes, deadline):
    if not indexes:
        return {}
    executable = os.environ.get("CAREER_TESSERACT") or shutil.which("tesseract")
    if not executable:
        raise OCRUnavailable("Tesseract is unavailable")
    try:
        from pypdfium2 import PdfDocument
        import PIL.Image  # Required for PdfBitmap.to_pil().
    except ImportError as exc:
        raise OCRUnavailable("OCR dependencies are unavailable") from exc

    result = {}
    with PdfDocument(data) as document:
        for index in indexes:
            if deadline - monotonic() < 1:
                raise ValueError("Scanned PDF exceeded the OCR time budget")
            with closing(document[index]) as page:
                width, height = page.get_size()
                if not all(math.isfinite(value) and value > 0 for value in (width, height)):
                    raise ValueError("Invalid PDF page dimensions")
                scale = min(3, 2400 / max(width, height))
                with closing(page.render(scale=scale)) as bitmap:
                    with bitmap.to_pil() as image, io.BytesIO() as png:
                        image.save(png, format="PNG")
                        raster = png.getvalue()
            remaining = deadline - monotonic()
            if remaining <= 0:
                raise ValueError("Scanned PDF exceeded the OCR time budget")
            try:
                process = subprocess.run(
                    [executable, "stdin", "stdout", "-l", "eng", "--dpi", "216"],
                    input=raster,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.DEVNULL,
                    timeout=min(5, remaining),
                    check=True,
                    env={**os.environ, "OMP_THREAD_LIMIT": "1"},
                    preexec_fn=limit_child,
                )
            except FileNotFoundError as exc:
                raise OCRUnavailable("Tesseract is unavailable") from exc
            except (subprocess.TimeoutExpired, subprocess.CalledProcessError) as exc:
                raise ValueError("Could not read a scanned PDF page") from exc
            result[index] = process.stdout.decode("utf-8").strip()
    return result
