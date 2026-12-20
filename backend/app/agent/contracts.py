"""Shared conversation contracts for rules, trained suggestions, and user corrections."""

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Protocol


class State(StrEnum):
    NEW = "new_conversation"
    IDENTIFY = "incident_identification"
    COLLECT = "information_gathering"
    CLARIFY = "clarification_required"
    READY = "report_ready"
    COMPLETED = "completed"


class AnswerStatus(StrEnum):
    PROVIDED = "provided"
    INFERRED = "inferred"
    UNKNOWN = "unknown"
    SKIPPED = "skipped"


@dataclass(frozen=True)
class Fact:
    value: object
    status: AnswerStatus
    source_message_id: str
    direct_answer: bool = False


@dataclass(frozen=True)
class CategorySuggestion:
    candidates: tuple[str, ...]
    reasons: tuple[str, ...] = ()
    method: str = "deterministic_rules"
    confidence: float | None = None


class CategoryDetector(Protocol):
    def detect(self, text: str) -> CategorySuggestion: ...


class InformationExtractor(Protocol):
    def extract(self, text: str, context: "Context", message_id: str) -> dict[str, Fact]: ...


@dataclass
class Context:
    state: State = State.NEW
    facts: dict[str, Fact] = field(default_factory=dict)
    category: str | None = None
    last_suggestion: dict = field(default_factory=dict)
    category_confirmed: bool = False
    category_method: str = "deterministic_rules"
    category_confidence: float | None = None
    pending_question: str | None = None
    asked_questions: list[str] = field(default_factory=list)
    guidance_given: set[str] = field(default_factory=set)

    language: str = "en"
    preferred_language: str | None = None
    corrected_fields: list[str] = field(default_factory=list)
    last_topics: list[str] = field(default_factory=list)

    def answered(self, key: str) -> bool:
        """Unknown/skipped answers count as addressed, never as invented facts."""
        fact = self.facts.get(key)
        return fact is not None and fact.status != AnswerStatus.INFERRED
