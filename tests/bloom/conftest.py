from io import BytesIO

import httpx
import pytest
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from api.main import create_api


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture
def app(tmp_path):
    return create_api(tmp_path / "public.db")


@pytest.fixture
async def client(app):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app),
        base_url="http://test",
        headers={"X-Career-Request": "1"},
    ) as client:
        yield client


@pytest.fixture
def pdf():
    def build(*pages: str | None, password: str | None = None) -> bytes:
        writer = PdfWriter()
        font = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }
        )
        for text in pages:
            page = writer.add_blank_page(width=612, height=792)
            if text is None:
                stream = DecodedStreamObject()
                stream.set_data(
                    b"q 80 0 0 80 50 600 cm BI /W 1 /H 1 /BPC 8 /CS /G ID \x80 EI Q"
                )
                page.replace_contents(stream)
            elif text:
                page[NameObject("/Resources")] = DictionaryObject(
                    {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}
                )
                stream = DecodedStreamObject()
                encoded = text.encode("ascii").hex()
                stream.set_data(
                    f"BT /F1 12 Tf 50 700 Td <{encoded}> Tj ET".encode("ascii")
                )
                page.replace_contents(stream)
        if password is not None:
            writer.encrypt(password)
        output = BytesIO()
        writer.write(output)
        return output.getvalue()

    return build
