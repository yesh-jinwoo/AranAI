"""Authorized-turn adapter. The model receives no callable tools or database session."""

import logging
import re
from app.agent.routing import route
from app.agent.intent import greeting, submission_status
from app.llm.composition import INJECTION, compose, evidence_rows
from app.llm.language import BOUNDARY, local_notice
from app.llm.followup import (
    intent,
    output_language,
    count_points,
    numbered_supports,
    recall,
)
from app.llm.memory import current_sections
from app.llm.composition import refs, reviewed, fallback
from app.agent.questions import QUESTIONS

EVIDENCE = re.compile(
    r"(?:my|uploaded|confirmed|this|the) (?:receipt|document|timeline|upload)|(?:summari[sz]e|explain|interpret|timeline).*?(?:evidence|receipt|document)|என் ஆவணம்",
    re.I,
)


def respond(provider, agent, db, ctx, clean, message_id, memory, used_sections):
    action = intent(clean)
    lang = output_language(clean, ctx, action)
    hits = []
    if INJECTION.search(clean) or re.search(
        r"\b(?:weather|movie recommendations|football scores|bake a cake|write a poem)\b",
        clean,
        re.I,
    ):
        notices, interrupted, mode = [BOUNDARY[ctx.language]], True, "boundary"
    elif (welcome := greeting(clean, ctx.preferred_language)) is not None:
        return [welcome], True, "greeting"
    elif (answer := submission_status(clean, lang)) is not None:
        return [answer], True, "submission_status"
    elif action == "language":
        return (
            [
                {
                    "en": "I’ll reply in English.",
                    "ta": "இனி தமிழில் பதிலளிக்கிறேன்.",
                    "ta-Latn": "Inime Tanglish-la badhil solren.",
                }[lang]
            ],
            True,
            "language_preference",
        )
    elif action in {"recall", "missing"}:
        facts = memory.incident["confirmed"]
        if action == "recall":
            notices = [recall(facts, lang)]
        else:
            notices = [
                QUESTIONS[k] for k in memory.incident["missing"] if k in QUESTIONS
            ] or ["Your incident details are ready for review."]
        # These values are direct projections of the authorized incident record.
        return (
            ["\n".join(local_notice(n, ctx) for n in notices)],
            True,
            "incident_record",
        )
    elif action in {"rewrite", "links", "next", "related"}:
        return respond_to_reference(
            provider, db, ctx, clean, memory, used_sections, action, lang
        )
    elif (
        re.search(r"actually|correction|correct", clean, re.I)
        and re.search(r"amount|loss", clean, re.I)
        and not re.search(r"\d", clean)
    ):
        ctx.pending_question = "financialLoss"
        return (
            [local_notice(QUESTIONS["financialLoss"], ctx)],
            True,
            "clarify_correction",
        )
    elif EVIDENCE.search(clean) and re.search(
        r"summar|interpret|explain|timeline|what .*show|list|விளக்க", clean, re.I
    ):
        rows = evidence_rows(ctx)
        notices = (
            [
                "You confirmed these details from a document: " + row + "."
                for row in rows
            ]
            if rows
            else [
                "There are no confirmed document details yet. Review the extracted fields first."
            ]
        )
        if (
            rows
            and not any("date =" in row for row in rows)
            and not ctx.answered("occurredAt")
        ):
            notices.append(
                "The document date is unconfirmed. If you know it, you may confirm it for the timeline."
            )
        interrupted, mode = True, "evidence"
    else:
        notices, interrupted = route(agent, db, ctx, clean, message_id, collected=hits)
        checked = reviewed(hits)
        used_sections.extend(c.id for c, _ in checked)
        count = count_points(clean)
        if interrupted and checked and all(c.topic == "evidence" for c, _ in checked) and count is not None:
            if not 1 <= count <= 6:
                return ["I can summarize this guidance in one to six points."], True, "format_limit"
            points = numbered_supports("", checked, count, lang)
            if points:
                answer = "\n".join(
                    f"{i}. {sentence} [{source.id}]"
                    for i, (sentence, (_, source)) in enumerate(points, 1)
                )
                return [answer + "\n\n" + refs(checked)], True, "verified_summary"
        if hits and not interrupted:
            # An incident statement also has an authoritative state-machine question.
            # Keep both guidance and that question, without sending citation text as a prompt.
            guidance, reason = compose(
                provider, ctx, clean, notices[:1], hits, "guidance", lang, memory
            )
            return (
                guidance + [local_notice(n, ctx) for n in notices[1:]],
                interrupted,
                reason,
            )
        mode = "guidance" if hits else "conversation"
        if (
            not hits
            and interrupted
            and notices
            and "do not have verified guidance" in notices[0]
        ):
            notices = [BOUNDARY[ctx.language]]
    if not hits:
        notices = [local_notice(n, ctx) for n in notices]
    result, reason = compose(provider, ctx, clean, notices, hits, mode, lang, memory)
    logging.getLogger("uvicorn.error").debug("ARAN generation outcome=%s", reason)
    return result, interrupted, reason


def respond_to_reference(provider, db, ctx, clean, memory, used_sections, action, lang):
    hits = current_sections(db, memory, ctx, earlier_link=action == "links")
    if hits:
        if action == "next":
            from app.knowledge.retrieval import retrieve

            sequence = {
                "evidence": "submit",
                "submit": "track",
                "report": "evidence",
            }
            next_topic = sequence.get(hits[-1][0].topic)
            if next_topic:
                hits = reviewed(
                    retrieve(db, clean, ctx.category, selected_topics=[next_topic])
                )
                if not hits:
                    return (
                        ["I cannot verify the next step for this guidance."],
                        True,
                        "unverified_source",
                    )
        used_sections.extend(c.id for c, _ in hits)
        if action == "links":
            return [refs(hits)], True, "verified_links"
        if (
            action == "rewrite"
            and lang != "en"
            and re.search(r"in(?:to)? (?:tamil|tanglish|thanglish)", clean, re.I)
            and not count_points(clean)
        ):
            return fallback(hits, lang, []), True, "reviewed_translation"
        count = count_points(clean)
        if count is not None:
            if not 1 <= count <= 6:
                return (
                    ["I can summarize this guidance in one to six points."],
                    True,
                    "format_limit",
                )
            points = numbered_supports(memory.previous, hits, count, lang)
            supports = [sentence for sentence, _ in points]
            if supports:
                if all(c.topic == "evidence" for c, _ in hits) or (memory.origin and memory.origin != "ollama"):
                    # The previous answer already used reviewed source wording.
                    result, reason = supports, "verified_summary"
                else:
                    result, reason = compose(
                        provider,
                        ctx,
                        clean,
                        supports,
                        [pair for _, pair in points],
                        "rewrite",
                        lang,
                        memory,
                    )
                if reason == "ollama":
                    lines = [
                        re.sub(r"^\d+\.\s*", "", line)
                        for line in result[0].splitlines()
                    ]
                else:
                    lines = supports
                answer = "\n".join(
                    f"{i}. {line} [{pair[1].id}]"
                    for i, (line, (_, pair)) in enumerate(zip(lines, points), 1)
                )
                return [answer + "\n\n" + refs(hits)], True, reason
        notices, reason = compose(
            provider, ctx, clean, [], hits, "guidance", lang, memory
        )
        return notices, True, reason
    if memory.origin == "incident_record" and action == "rewrite":
        if memory.previous and "?" in memory.previous:
            from dataclasses import replace

            return (
                [
                    "\n".join(
                        local_notice(QUESTIONS[k], replace(ctx, language=lang))
                        for k in memory.incident["missing"]
                        if k in QUESTIONS
                    )
                ],
                True,
                "incident_record",
            )
        return [recall(memory.incident["confirmed"], lang)], True, "incident_record"
    if memory.sections or " · https://" in memory.previous:
        return (
            ["The earlier source is no longer available for verified guidance."],
            True,
            "unverified_source",
        )
    if ctx.pending_question in QUESTIONS and (action == "next" or memory.previous):
        question = QUESTIONS[ctx.pending_question]
        notices, reason = compose(
            provider,
            ctx,
            clean,
            [local_notice(question, ctx)],
            [],
            "conversation",
            lang,
            memory,
        )
        return notices, True, reason
    return ["Which earlier answer would you like me to use?"], True, "no_antecedent"
