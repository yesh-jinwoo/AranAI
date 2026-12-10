"""Render personal-record questions from the same read model as the API."""
import re
from app.agent.detector import CATEGORIES
from app.llm.composition import INJECTION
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


def record_answer(db, incident, ctx, text):
    if INJECTION.search(text):
        return None
    action = intent(text)
    stripped = text.strip()
    if re.fullmatch(r"(?:what|show(?: me)?) (?:my )?(?:confirmed )?evidence(?: (?:have I|did I) confirm(?:ed)?(?: so far)?)?[?!. ]*", stripped, re.I):
        action = "evidence"
    elif re.fullmatch(r"(?:how much (?:money )?did I (?:say I |report )?(?:losing|lose)|what is my reported (?:financial )?loss)[?!. ]*", stripped, re.I):
        action = "loss"
    elif re.fullmatch(r"(?:(?:have|did) I (?:told|tell) you when (?:it|the incident) happened|have I (?:given|provided) the incident date|when did I say (?:it|the incident) happened)[?!. ]*", stripped, re.I):
        action = "date"
    elif re.fullmatch(r"(?:is my (?:incident information|incident|information)|is it) ready for (?:a|the) report[?!. ]*|can I prepare a (?:draft )?report(?: now)?[?!. ]*", stripped, re.I):
        action = "readiness"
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
