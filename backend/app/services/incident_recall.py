"""Render personal-record questions from the same read model as the API."""
import re
from app.agent.detector import CATEGORIES
from app.llm.composition import contains_directive
from app.llm.followup import FIELD_LABELS, intent, recall
from app.llm.language import local_notice
from app.schemas.consolidated import Money
from app.services.consolidation import consolidate


def display(value):
    if isinstance(value, Money):
        return f"{value.currency} {value.amount}"
    if isinstance(value, list):
        return ", ".join(value)
    return str(value)


def record_answer(db, incident, ctx, text, goal=None):
    if contains_directive(text):
        return None
    from app.agent.objective import G
    action = intent(text)
    if goal and goal.primary == G.RECALL:
        action = goal.field or action
        if action in {"financialLoss","platform"}:
            fact = ctx.facts.get(action)
            if fact and fact.value:
                value = display(fact.value) if action == "platform" else f"INR {fact.value['amount']:.2f}"
                if goal.lang != "en":
                    return recall({action:value}, goal.lang)
                return f"You mentioned {value}." if action=="platform" else f"You reported a loss of {value}. Please review it before filing."
            return "I have no recorded value for that detail yet."
    stripped = text.strip()
    if re.fullmatch(r"(?:what|show(?: me)?) (?:my )?(?:confirmed )?evidence(?: (?:have I|did I) confirm(?:ed)?(?: so far)?)?[?!. ]*", stripped, re.I):
        action = "evidence"
    elif re.fullmatch(r"(?:how much (?:money )?did I (?:say I |report )?(?:losing|lose)|what is my reported (?:financial )?loss)[?!. ]*", stripped, re.I):
        action = "loss"
    elif re.fullmatch(r"(?:(?:have|did) I (?:told|tell) you when (?:it|the incident) happened|have I (?:given|provided) the incident date|when did I say (?:it|the incident) happened)[?!. ]*", stripped, re.I):
        action = "date"
    elif re.fullmatch(r"(?:is my (?:incident information|incident|information)|is it) ready for (?:a|the) report[?!. ]*|can I prepare a (?:draft )?report(?: now)?[?!. ]*", stripped, re.I):
        action = "readiness"
    if (goal and goal.primary == G.PRIVACY) or re.search(r"\b(?:personal (?:information|data|details)|data about me)\b", text, re.I) and re.search(r"sav|stor|retain|keep|record", text, re.I):
        fields = [key for key, fact in ctx.facts.items() if fact.value is not None and not key.startswith("evidence_")]
        return (
            "This session stores chat messages after sensitive-value filtering, including this question. "
            "Filtering can miss private details. Recorded incident fields: "
            + (", ".join(fields) or "none")
            + f". Attachments: {len(incident.evidence)}. Report records: {len(incident.reports)}. "
            "Anonymous access expires seven days after session creation. Stored data may remain until cleanup runs. "
            "You can delete the conversation. Please keep credentials out of chat."
        )
    if re.search(r"\b(?:which|what|how much|remind|recall)\b", text, re.I) and re.search(
        r"\b(?:mention\w*|told|tell|said|say|recorded|reported|gave|give|remember|shared)\b", text, re.I
    ):
        if re.search(r"\b(?:amount|loss|how much|sum)\b", text, re.I):
            loss = ctx.facts.get("financialLoss")
            if loss and isinstance(loss.value, dict):
                return f"You reported a loss of INR {loss.value['amount']:.2f}. Please review it before filing."
            return "I have no recorded loss amount. What amount did you lose, if any?"
        if re.search(r"\b(?:platform|app|service|account)\b", text, re.I):
            platform = ctx.facts.get("platform")
            if platform and platform.value:
                return f"You mentioned {platform.value}."
            return "I have no recorded platform yet. Which service was involved?"
    if action not in {"recall","evidence","date","loss","readiness","missing"}:
        return None
    rec = consolidate(db, incident)
    lang = ctx.preferred_language or ctx.language
    if action == "missing":
        questions = rec.completeness.followUpQuestions
        return "\n".join(local_notice(q, ctx) for q in questions) or "No further questions are pending."
    if action == "readiness":
        return ("You can prepare a draft. " if rec.completeness.draftReady else "") + " ".join(rec.completeness.reasons or ["Your recorded details are available for review."])
    documents = [f"{f.key}: {display(f.value)} (attachment {i}, page {f.page or 'unknown'})"
                 for i,e in enumerate(rec.evidence,1) for f in e.confirmed]
    if action == "evidence":
        return recall({"confirmedDocuments":documents},lang) if documents else "No evidence fields have been confirmed."
    values = {}
    if rec.classification.confirmed:
        values["category"] = CATEGORIES[rec.classification.confirmed]
    keys = {"loss":["financialLoss"],"date":["occurredAt"]}.get(action, FIELD_LABELS)
    for k in keys:
        fact = rec.facts.get(k)
        if fact and fact.status == "provided":
            rendered = display(fact.value)
            if k == "description" and len(rendered) > 240:
                rendered = rendered[:237] + "..."
            values[k] = rendered
    if action in {"loss","date"}:
        key = next(iter(keys))
        fact = rec.facts.get(key)
        return recall({key: values.get(key, fact.status if fact else "not provided")},lang)
    if documents:
        values["confirmedDocuments"] = documents
    # Original testimony may contain a superseded amount. Prefer current fields.
    if not values and (description := rec.facts.get("description")) and description.value:
        return "Your incident description: " + display(description.value)
    return recall(values,lang)
