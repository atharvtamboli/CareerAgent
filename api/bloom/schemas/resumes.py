from pydantic import BaseModel, Field


class ExtractedResume(BaseModel):
    text: str = Field(
        description="Extracted text in page order, separated by blank lines."
    )
    page_count: int
    pages_without_text: list[int] = Field(
        description="One-based page numbers without selectable text."
    )


class ErrorResponse(BaseModel):
    code: str
    message: str
