"""Select one response owner. A guidance interruption does not answer a pending field."""

import re
from app.agent.intent import (
    explicit_category,
    greeting,
    parse_evidence_request,
    parse_fact_correction,
    parse_pdf_download_request,
    parse_report_request,
    parse_report_review_request,
    parse_timeline_request,
    submission_status,
)
from app.agent.diagnostics import record, trace_turn
from app.knowledge.retrieval import guidance

MIXED = re.compile(
    r"^(.+?[.!;])\s+((?:(?:where|how|what|which|can I|should I|enga|epdi|complaint|report)\b|எங்க|எப்பட|புகார்|என்ன).+)$", re.I | re.S
)
AFFIRM = re.compile(
    r"(?:yes[, ]+)?(?:the |that |this )?(?:suggested )?category is (?:correct|right)[.!]?",
    re.I,
)


def route(agent, db, ctx, text, message_id, confirm=None, collected=None, objective=None):
    with trace_turn(agent.detector):
        if confirm or (
            ctx.category
            and ctx.pending_question == "category"
            and AFFIRM.fullmatch(text.strip())
        ):
            record(intent="confirm_category")
            return agent.turn(ctx, "", message_id, confirm or ctx.category), False
        if (welcome := greeting(text, ctx.preferred_language)) is not None:
            record(intent="greeting")
            return [welcome], True
        if (answer := submission_status(text, ctx.preferred_language or ctx.language)) is not None:
            record(intent="submission_status")
            return [answer], True
        if parse_pdf_download_request(text) is not None:
            record(intent="pdf_download")
            return ["Please review and approve your report first; once approved, you can download the PDF from the Report Review panel."], True
        if parse_report_request(text) is not None:
            record(intent="report_draft")
            return ["Preparing your incident report draft for review."], True
        if parse_timeline_request(text) is not None:
            record(intent="timeline")
            return ["Retrieving your incident timeline for review."], True
        if parse_evidence_request(text) is not None:
            record(intent="evidence_summary")
            return ["Retrieving your evidence summary for review."], True
        if parse_report_review_request(text) is not None:
            record(intent="report_review")
            return ["Opening your report review status. Final approval must be confirmed explicitly in the review panel."], True
        if parse_fact_correction(text) is not None:
            record(intent="correction")
            return ["Updated the incident detail without restarting the questionnaire."], True
        correction = bool(
            re.match(
                r"^(?:(?:actually|no|wait|sorry)[,;\s]+)?(?:(?:change|correct|switch)\s+(?:the\s+)?category)\b",
                text.strip(),
                re.I,
            )
        )
        if correction or (
            ctx.pending_question == "category" and explicit_category(text)
        ):
            record(intent="correction" if correction else "confirm_category")
            return agent.turn(ctx, text, message_id), False
        # A conversational prefix does not change an explicit request into a field answer.
        query = re.sub(
            r"^(?:actually|yes|no)[,;]\s*(?=(?:where|what|which|how|can I|should I)\b)",
            "",
            text.strip(),
            flags=re.I,
        )
        answered, replies = guidance(db, query, ctx, collected) if query else (False, [])
        if objective and objective.primary in {"guidance","followup","reporting","evidence","track","recovery"}:
            # Never offer a question to the field extractor even if punctuation
            # or a localized request marker was missed by knowledge retrieval.
            from app.knowledge.retrieval import UNKNOWN
            answered = True
            replies = replies or [UNKNOWN]
        if answered:
            mixed = MIXED.match(text)
            if (
                mixed and (objective is None or "new" in objective.secondary)
                and not ctx.facts.get("description")
                and re.search(r"\b(?:my|me|mine|I|naan|en|cash|panam)\b|பணம்|மோசடி|இழந்", mixed[1], re.I)
            ):
                agent.turn(ctx, mixed[1], message_id)
            return replies, True
        if re.fullmatch(
            r"(?:hi|hello|thanks|thank you|never mind)[.! ]*", text.strip(), re.I
        ):
            record(intent="conversation_aside")
            return [
                "You can continue with your incident details or ask about evidence or reporting."
            ], True
        if re.match(r"\s*(?:actually|correct|change|switch)\b", text, re.I):
            record(intent="correction")
        elif ctx.pending_question and not replies:
            record(intent="field_answer")
        return replies + agent.turn(ctx, text, message_id), False
