"""Bounded schemas for untrusted model output. No provider text is executable."""

from pydantic import BaseModel, ConfigDict, Field
from typing import Literal


class Structured(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")


class QuestionDraft(Structured):
    text: str = Field(min_length=5, max_length=400)
    rationale: str = Field(default="", max_length=500)


class Plan(Structured):
    questions: list[QuestionDraft] = Field(min_length=1, max_length=5)


class ExtractedClaim(Structured):
    text: str = Field(min_length=5, max_length=700)
    quote: str = Field(min_length=12, max_length=500)
    question_id: str = Field(min_length=1, max_length=12)


class Extraction(Structured):
    claims: list[ExtractedClaim] = Field(default_factory=list, max_length=3)


class Contradiction(Structured):
    title: str = Field(min_length=3, max_length=200)
    detail: str = Field(min_length=5, max_length=1000)
    claim_ids: list[str] = Field(default_factory=list, max_length=6)


class QuestionAssessment(Structured):
    question_id: str = Field(min_length=1, max_length=12)
    status: Literal["answered", "partial", "pending"]


class Review(Structured):
    sufficient: bool = Field(strict=True)
    question_statuses: list[QuestionAssessment] = Field(min_length=1, max_length=8)
    gaps: list[str] = Field(default_factory=list, max_length=8)
    contradictions: list[Contradiction] = Field(default_factory=list, max_length=5)
    follow_up_questions: list[QuestionDraft] = Field(default_factory=list, max_length=3)


class Paragraph(Structured):
    text: str = Field(min_length=5, max_length=1800)
    claim_ids: list[str] = Field(min_length=1, max_length=6)


class Section(Structured):
    heading: str = Field(min_length=2, max_length=150)
    paragraphs: list[Paragraph] = Field(min_length=1, max_length=5)


class ReportDraft(Structured):
    title: str = Field(min_length=3, max_length=250)
    summary: str = Field(default="", max_length=800)
    sections: list[Section] = Field(min_length=1, max_length=6)
    limitations: list[str] = Field(default_factory=list, max_length=12)


class Critique(Structured):
    issues: list[str] = Field(default_factory=list, max_length=8)
