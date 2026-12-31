"""Output schemas (Pydantic). The JSON schema sent to Gemini is generated from these, and the same
models validate the answer in code, because Gemini guarantees JSON *shape*, not correct *content*,
and silently ignores minLength/maxLength/uniqueItems (structured-output docs).

Keep schemas flat and short-named: deep nesting, long enums and big maxItems make the API refuse
the schema with 400 ("too many states").
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, field_validator


class Finding(BaseModel):
    claim: str = Field(description="One factual statement, in plain words.")
    source_url: str = Field(description="Full https URL of the page the claim comes from.")
    quote: str = Field(description="Exact words copied from that page that support the claim. At most 60 words.")
    jurisdiction: str = Field(description="e.g. BC, Canada (federal), Ontario, or 'n/a'.")
    confidence: Literal["high", "medium", "low"]

    # Enforced in code because the API ignores length limits.
    @field_validator("quote")
    @classmethod
    def quote_size(cls, v: str) -> str:
        words = len(v.split())
        if words == 0:
            raise ValueError("quote is empty")
        if words > 80:
            raise ValueError(f"quote has {words} words; max 80")
        return v

    @field_validator("source_url")
    @classmethod
    def url_shape(cls, v: str) -> str:
        if not v.startswith(("http://", "https://")):
            raise ValueError("source_url must start with http:// or https://")
        return v


class ResearchAnswer(BaseModel):
    question: str
    answer: str = Field(description="Direct answer in 2 to 6 sentences. Say 'not found' if the sources do not answer it.")
    findings: list[Finding] = Field(description="Each claim the answer relies on, with its source and quote.", max_length=20)
    gaps: list[str] = Field(description="What could not be confirmed from the sources.", max_length=10)


class SupportVerdict(BaseModel):
    verdict: Literal["supported", "partial", "unsupported"]
    reason: str = Field(description="One sentence.")


class DocSection(BaseModel):
    """For the Oracle Prime primer: section a legal document."""
    heading: str
    start_marker: str = Field(description="First 8 to 12 words of the section, copied exactly.")
    purpose: str
    key_points: list[str] = Field(max_length=8)


class DocMap(BaseModel):
    doc_type: str
    sections: list[DocSection] = Field(max_length=40)


class CriticVerdict(BaseModel):
    id: str = Field(description="The entry's id, copied exactly.")
    verdict: Literal["RIGHT", "WRONG", "MISSING A PIECE", "CAN'T TELL"]
    reason: str = Field(description="One sentence.")
    source_words: str = Field(description="3 to 14 exact words from the source; empty for RIGHT or CAN'T TELL.")


class CriticAnswer(BaseModel):
    verdicts: list[CriticVerdict]


class MadeCase(BaseModel):
    kind: Literal["PAIR A", "PAIR B", "TRAP", "CLOSE CALL"]
    pair: str = Field(description="The same short name for both cases of a pair; empty otherwise.")
    facts: str = Field(description="3 to 5 plain sentences. Invented people.")
    changed_fact: str = Field(description="For PAIR B: the one fact that differs from PAIR A; empty otherwise.")
    law: str = Field(description="Which Act or case applies.")
    order: Literal["FINAL", "TEMPORARY", "AGREEMENT", "NONE"]
    answer: Literal["YES", "NO", "DEPENDS"]
    reason: str = Field(description="One or two sentences.")
    mistake: str = Field(description="The mistake most people would make.")
    source: int = Field(description="Number of the source the words come from.")
    place: str = Field(description="Section or paragraph number as printed in the source.")
    words: str = Field(description="3 to 14 exact words copied from that source.")


class MadeCases(BaseModel):
    cases: list[MadeCase]
    not_covered: list[str] = Field(description="What the sources given don't settle.")


class SiteRule(BaseModel):
    page: int = Field(description="Number of the page under this link that the words come from.")
    rule: str = Field(description="One plain sentence in your own words.")
    words: str = Field(description="5 to 25 exact words copied from that page.")
    section: str = Field(description="Act and section if the page names one, else NOT SAID.")
    date: str = Field(description="The page's own date, else NOT SAID.")


class SiteEntry(BaseModel):
    id: str = Field(description="The link's id, copied exactly.")
    who: str
    kind: Literal["ACT", "COURT", "TRIBUNAL", "GOVERNMENT", "TEACHING", "OTHER"]
    place: str
    rules: list[SiteRule] = Field(max_length=5)


class SiteRules(BaseModel):
    links: list[SiteEntry]


SCHEMAS: dict[str, type[BaseModel]] = {
    "research_answer": ResearchAnswer,
    "support_verdict": SupportVerdict,
    "doc_map": DocMap,
    "critic_answer": CriticAnswer,
    "made_cases": MadeCases,
    "site_rules": SiteRules,
}
