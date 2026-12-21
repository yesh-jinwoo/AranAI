"""Authorized-turn adapter. The model receives no callable tools or database session."""

import logging
import re

from app.agent.diagnostics import mark_path, measure
from app.agent.intent import greeting, submission_status
from app.agent.objective import G, recognize
from app.agent.questions import QUESTIONS
from app.agent.routing import route
from app.llm.composition import (
    compose,
    contains_directive,
    evidence_rows,
    fallback,
    refs,
    reviewed,
)
from app.llm.followup import (
    count_points,
    intent,
    numbered_supports,
    output_language,
    recall,
)
from app.llm.language import BOUNDARY, local_notice
from app.llm.memory import current_sections

EVIDENCE = re.compile(
    r"(?:my|uploaded|confirmed|this|the) (?:receipt|document|timeline|upload)|(?:summari[sz]e|explain|interpret|timeline).*?(?:evidence|receipt|document)|என் ஆவணம்",
    re.IGNORECASE,
)


def orchestrate(
    provider, agent, db, item, ctx, clean, message_id, used_sections, goal=None
):
    """Only authorized sanitized turns reach this read/compose boundary."""
    from app.llm.memory import load
    from app.services.incident_recall import record_answer

    goal = goal or recognize(clean, ctx)
    if goal.primary == G.OUTSIDE:
        mark_path("domain_boundary")
        return [BOUNDARY[goal.lang]], True, "controlled"
    if goal.primary == G.UNSAFE or contains_directive(clean):
        return [BOUNDARY[ctx.language]], True, "injection_filtered"
    if goal.loss_review:
        # The figures are a preview only. Keep established facts, pending fields
        # and report approvals intact. Only an opening narrative needs intake.
        ctx.language = goal.lang
        if goal.reference == "preview":
            return [goal.loss_review.prompt(goal.lang)], True, "loss_review"
        if not ctx.facts and not ctx.pending_question and not goal.loss_review.additional:
            agent.turn(ctx, clean, message_id)
        notices = []
        if "financial" not in ctx.last_topics:
            from app.knowledge.retrieval import retrieve
            hits = reviewed(retrieve(db, clean, ctx.category, selected_topics=["financial", "bank"]))
            if hits:
                used_sections.extend(c.id for c, _ in hits)
                ctx.last_topics = [c.topic for c, _ in hits]
                notices = fallback(hits, goal.lang, [])
            else:
                notices = [local_notice("Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords.", ctx)]
        notices.append(goal.loss_review.prompt(goal.lang))
        return notices, True, "loss_review"
    if goal.reference == "possible_loss":
        loss = ctx.facts.get("financialLoss")
        reply = "A hypothetical loss does not change your report."
        if loss and loss.value and loss.value.get("amount") is not None:
            reply += f" Your reported loss remains INR {loss.value['amount']:.2f}."
        return [reply + " If another debit occurs, record it separately and contact your bank promptly."], True, "hypothetical"
    if goal.reference == "recovery_guarantee":
        return ["I cannot guarantee a refund or recovery of lost money. Contact your bank or payment provider promptly to ask about the transaction."], True, "recovery_limits"
    if goal.reference == "submission":
        return [submission_status(clean, goal.lang)], True, "submission_status"
    if goal.reference == "denied_loss" and goal.primary == G.UNCERTAIN:
        reply = {
            "ta": "அந்தத் தொகையை இழப்பாகப் பதிவு செய்யவில்லை. பதிவு செய்த விவரங்கள் மாறவில்லை. சரியான தொகை தெரிந்தால் சொல்லலாம்.",
            "ta-Latn": "Andha thogaiyai loss-aa kurikkala. Pazhaya details maarala. Sariyaana thogai therinja sollunga.",
        }.get(goal.lang, "I left the record unchanged. If you know the correct loss, you can tell me the amount.")
        return [reply], True, "clarification"
    if goal.reference == "action" and goal.primary == G.UNCERTAIN:
        return [{"ta":"இது இன்னும் முடிவாகவில்லை. செய்து முடித்ததும் சொல்லுங்கள்.","ta-Latn":"Mudichathukku appuram sollunga. Ippo completed-nu kurikkala."}.get(goal.lang,"I’ll leave that step unconfirmed. Let me know if you complete it.")],True,"action_pending"
    from app.agent.extraction import reported_service_contact

    # An added fact can itself document an action. Keep the intent proposal
    # intact and reuse the same validation and append-only action handling.
    if goal.primary in {G.COMPLETED, G.NEGATED} or (
        goal.primary == G.ADD and reported_service_contact(clean)
    ):
        from app.agent.contracts import AnswerStatus, Fact
        from app.agent.questions import missing

        # Extract only actions. Never consume a different pending field.
        updates = agent.extractor.extract(clean, ctx, message_id)
        if "complaintSubmitted" in updates:
            ctx.facts["complaintSubmitted"] = updates["complaintSubmitted"]
        if goal.primary == G.NEGATED:
            return [{"ta":"இந்த நடவடிக்கையை முடித்ததாகப் பதிவு செய்யவில்லை.","ta-Latn":"Idhai mudichadha kurikkala."}.get(goal.lang,"I won’t mark that action as completed.")], True, "action_not_taken"
        if "actionsTaken" not in updates:
            prompt = {
                "ta": "இந்த நடவடிக்கையை முடித்துவிட்டீர்களா அல்லது செய்ய நினைக்கிறீர்களா?",
                "ta-Latn": "Idha mudichiteengala illa panna yosikkireengala?",
            }.get(goal.lang, "Have you already taken that step or are you considering it?")
            return [prompt], True, "clarification"
        old = ctx.facts.get("actionsTaken")
        values = list(old.value) if old and isinstance(old.value, list) else []
        if len(values) >= 20 or len(clean) > 500:
            return (
                ["Please review the existing action list or give a shorter update."],
                True,
                "clarification",
            )
        if clean not in values:
            values.append(clean)
        ctx.facts["actionsTaken"] = Fact(values, AnswerStatus.PROVIDED, message_id)
        if ctx.pending_question == "actionsTaken":
            ctx.pending_question = next(iter(missing(ctx)), None)
        return [{"ta":"நீங்கள் எடுத்த நடவடிக்கையைப் பதிவு செய்தேன்.","ta-Latn":"Neenga senja action-a kurichitten."}.get(goal.lang,"I’ve noted the action you reported.")], True, "incident_record"
    answer = (
        record_answer(db, item, ctx, clean, goal)
        if goal.primary
        not in {G.HYPOTHETICAL, G.LINKS, G.TRANSLATE, G.SIMPLIFY, G.EXPLAIN, G.SUMMARY}
        else None
    )
    if answer is not None:
        return [answer], True, "incident_record"
    with measure("memory_ms"):
        memory = load(db, item, ctx, getattr(provider, "settings", None))
        if goal.primary == G.LINKS and not memory.cited_sections:
            from app.llm.memory import prior_citations
            memory.cited_sections = prior_citations(db, item)[:6]
    answers, interrupted, reason = respond(
        provider, agent, db, ctx, clean, message_id, memory, used_sections, goal
    )
    description = ctx.facts.get("description")
    if (
        interrupted
        and ctx.language == "en"
        and description
        and used_sections
        and re.search(r"\b(?:that|this|it|advice)\b", clean, re.IGNORECASE)
        and re.search(
            r"\b(?:did not|didn't|never) (?:enter|type|submit|give|share) (?:any information|anything|any details)\b",
            str(description.value),
            re.IGNORECASE,
        )
        and (ctx.category == "phishing" or "phishing" in ctx.last_topics)
    ):
        answers[0] = (
            "You said you entered no information, so I won’t assume your credentials were disclosed. "
            + answers[0]
        )
    return answers, interrupted, reason


def contextual_answer(provider, db, ctx, clean, memory, used_sections, lang):
    """Compose from scoped evidence, never use a generic refusal as a source."""
    from app.knowledge.retrieval import retrieve

    description = ctx.facts.get("description")
    narrative = str(description.value) if description else ""
    if ctx.category == "phishing" and re.search(
        r"\b(?:that|this|it|advice)\b", clean, re.IGNORECASE
    ):
        hits = reviewed(retrieve(db, clean, ctx.category, selected_topics=["phishing"]))
        if hits:
            used_sections.extend(c.id for c, _ in hits)
            result, reason = compose(
                provider, ctx, clean, [], hits, "guidance", lang, memory
            )
            return result, True, reason
    hits = current_sections(db, memory, ctx)
    if hits and re.search(
        r"\b(that|this|it|there|those|afterwards)\b", clean, re.IGNORECASE
    ):
        used_sections.extend(c.id for c, _ in hits)
        result, reason = compose(
            provider, ctx, clean, [], hits, "guidance", lang, memory
        )
        return result, True, reason
    facts = memory.incident["confirmed"]
    if facts or narrative:
        summary = (
            recall(facts, lang)
            if facts
            else local_notice(QUESTIONS["description"], ctx)
        )
        if lang == "en":
            summary += "\nWhich part should we look at together — what happened, evidence or reporting?"
        if facts and re.search(
            r"\b(my|mine|said|mentioned|earlier|remember|first|previous|details|already)\b",
            clean,
            re.IGNORECASE,
        ):
            answer, reason = compose(
                provider, ctx, clean, [summary], [], "context", lang, memory
            )
            return answer, True, reason
        return [summary], True, "context_clarification"
    return [BOUNDARY[lang]], True, "domain_boundary"


def respond(provider, agent, db, ctx, clean, message_id, memory, used_sections, goal):
    action = goal.reference or intent(clean)
    lang = output_language(clean, ctx, action)
    scoped = scoped_guidance(
        provider,
        agent,
        db,
        ctx,
        clean,
        message_id,
        memory,
        used_sections,
        goal,
        action,
        lang,
    )
    if scoped is not None:
        return scoped
    hits = []
    if (welcome := greeting(clean, ctx.preferred_language)) is not None:
        return [welcome], True, "greeting"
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
        re.search(r"actually|correction|correct", clean, re.IGNORECASE)
        and re.search(r"amount|loss", clean, re.IGNORECASE)
        and not re.search(r"\d", clean)
    ):
        ctx.pending_question = "financialLoss"
        return (
            [local_notice(QUESTIONS["financialLoss"], ctx)],
            True,
            "clarify_correction",
        )
    elif EVIDENCE.search(clean) and re.search(
        r"summar|interpret|explain|timeline|what .*show|list|விளக்க",
        clean,
        re.IGNORECASE,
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
        previous_topics = ctx.last_topics
        with measure("routing_and_retrieval_ms"):
            notices, interrupted = route(
                agent, db, ctx, clean, message_id, collected=hits, objective=goal
            )
        # Section IDs belong to the reply. An interruption must not mutate intake.
        if provider is None and interrupted:
            ctx.last_topics = previous_topics
        checked = reviewed(hits)
        used_sections.extend(c.id for c, _ in checked)
        count = count_points(clean)
        if (
            interrupted
            and checked
            and all(c.topic == "evidence" for c, _ in checked)
            and count is not None
        ):
            if not 1 <= count <= 6:
                return (
                    ["I can summarize this guidance in one to six points."],
                    True,
                    "format_limit",
                )
            points = numbered_supports("", checked, count, lang)
            if points:
                answer = "\n".join(
                    f"{i}. {sentence} [{source.id}]"
                    for i, (sentence, (_, source)) in enumerate(points, 1)
                )
                return [answer + "\n\n" + refs(checked)], True, "verified_summary"
        if (
            interrupted
            and not hits
            and notices
            and "do not have verified guidance" in notices[0]
        ):
            from app.knowledge.retrieval import topics

            if topics(clean) or not (ctx.facts or memory.sections):
                return notices, True, "unverified_source"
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
            return contextual_answer(
                provider, db, ctx, clean, memory, used_sections, lang
            )
    if not interrupted and any(
        n.startswith(
            (
                "Contact your bank",
                "If you face immediate danger",
                "Use the provider’s official recovery",
            )
        )
        for n in notices
    ):
        return [local_notice(n, ctx) for n in notices], False, "urgent_guidance"
    if not hits and provider is None and not interrupted:
        return [local_notice(n, ctx) for n in notices], False, "controlled"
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
            and re.search(
                r"in(?:to)? (?:tamil|english|tanglish|thanglish)|tamil (?:la|le)|தமிழில்|ஆங்கிலத்தில்|தங்கிலிஷில்",
                clean,
                re.IGNORECASE,
            )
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
                if all(c.topic == "evidence" for c, _ in hits) or (
                    memory.origin and memory.origin != "ollama"
                ):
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
    if memory.sections or (action == "links" and memory.cited_sections) or " · https://" in memory.previous:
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


def scoped_guidance(
    provider,
    agent,
    db,
    ctx,
    clean,
    message_id,
    memory,
    used_sections,
    goal,
    action,
    lang,
):
    # Reuse reviewed sections for elliptical questions, without rewriting
    # the user message or handing a synthetic prompt to the classifier.
    from app.knowledge.retrieval import (
        DENIED_PROVIDER,
        PAYMENT_APP,
        provider_text,
        retrieve,
        topics,
    )

    platform = ctx.facts.get("platform")
    selected = goal.knowledge
    prefix = ""
    desc = ctx.facts.get("description")
    if submission_status(clean, lang):
        return [submission_status(clean, lang)], True, "submission_status"
    if goal.primary == G.HYPOTHETICAL:
        selected = topics(clean) or (
            ["phishing"]
            if re.search(r"otp|phish|password|link", clean, re.IGNORECASE)
            else []
        )
        if not selected:
            return (
                ["Which cybercrime risk would you like to understand?"],
                True,
                "clarification",
            )
        if lang == "en":
            prefix = "As a precaution, never share verification codes or passwords. "
    elif goal.primary == G.RECOVERY and not DENIED_PROVIDER.search(provider_text(clean)):
        selected = topics(
            "recover " + clean, ctx.category, platform.value if platform else None
        )
        if not selected and PAYMENT_APP.search(clean):
            return ([{
                "ta": "இந்தப் பணப்பரிவர்த்தனைச் செயலிக்கான கணக்கு மீட்பு வழிமுறைகளை என்னால் சரிபார்க்க முடியவில்லை.",
                "ta-Latn": "Indha payment app account recovery steps-ai ennaala verify panna mudiyala.",
            }.get(lang, "I don’t have verified account recovery steps for that payment app.")], True, "unverified_source")
        if not selected:
            selected = [
                c.topic
                for c, _ in current_sections(db, memory, ctx)
                if c.topic
                in {"instagram", "facebook", "whatsapp", "google", "microsoft"}
            ]
        if not selected:
            return (
                [{
                    "ta": "எந்த சேவையின் கணக்கை மீட்க விரும்புகிறீர்கள்?",
                    "ta-Latn": "Endha service account-ai meetka virumbureenga?",
                }.get(lang, "Which account provider are you trying to recover access to?")],
                True,
                "clarification",
            )
        if lang == "en" and re.search("phone|sim|number", clean, re.IGNORECASE):
            prefix = "I can’t verify whether your old phone is required. "
    elif (
        goal.primary == G.GUIDANCE
        and re.search("password", clean, re.IGNORECASE)
        and desc
        and re.search(
            r"did(?: not|n't) click|never clicked", str(desc.value), re.IGNORECASE
        )
    ):
        selected = ["phishing"]
        prefix = "You said you didn’t click. That alone doesn’t establish password exposure or a need to reset it. "
    elif (
        action == "next"
        and ctx.facts.get("actionsTaken")
        and ctx.facts["actionsTaken"].value
        and not memory.sections
    ):
        selected = ["evidence"]
        prefix = "You’ve already taken protective steps. " if lang == "en" else ""
    elif goal.primary == G.REPORTING and G.EVIDENCE in goal.secondary:
        selected = (["financial", "bank"] if G.URGENT in goal.secondary else []) + [
            "report",
            "evidence",
            "submit",
        ]
    elif (
        goal.primary in {G.EVIDENCE, G.REPORTING}
        and not topics(clean)
        and not re.search(
            "deadline|legal|law|fees|guarantee|punishment|how long|jurisdiction",
            clean,
            re.IGNORECASE,
        )
    ):
        selected = (
            ["evidence"]
            if goal.primary == G.EVIDENCE
            else ["report", "evidence", "submit"]
        )
    if selected:
        if G.NEW in goal.secondary:
            from app.agent.routing import MIXED

            mixed = MIXED.match(clean)
            if mixed and not ctx.facts.get("description"):
                agent.turn(ctx, mixed[1], message_id)
        hits = reviewed(retrieve(db, clean, ctx.category, selected_topics=selected))
        if not hits:
            if G.URGENT in goal.secondary:
                prefix = "Contact your bank or payment provider immediately using its official channel. "
            return (
                [prefix + "I do not have verified guidance for that question."],
                True,
                "unverified_source",
            )
        if G.URGENT in goal.secondary and not any(
            c.topic == "financial" for c, _ in hits
        ):
            prefix = "Contact your bank or payment provider immediately using its official channel. "
        used_sections.extend(c.id for c, _ in hits)
        if provider:
            ctx.last_topics = [c.topic for c, _ in hits]
        if prefix or goal.primary == G.HYPOTHETICAL:
            # Keep uncertainty and negation attached to reviewed wording.
            answers, reason = fallback(hits, lang, []), "verified_knowledge"
        else:
            answers, reason = compose(
                provider, ctx, clean, [], hits, "guidance", lang, memory
            )
        answers[0] = prefix + answers[0]
        return answers, True, reason
    if goal.primary in {G.FOLLOWUP, G.GUIDANCE} and re.search(
        "why.*fraud", clean, re.IGNORECASE
    ):
        return (
            [
                "The category is only a suggestion. Was the payment unauthorized, made under deception, or simply sent by mistake?"
            ],
            True,
            "clarification",
        )
