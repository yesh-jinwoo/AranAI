import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from app.agent.contracts import Fact, AnswerStatus
from app.agent import localized, scaled_money, loss_review

NO_LOSS = re.compile(
    r"\b(?:no (?:financial )?loss|no money (?:was )?lost|(?:did not|didn[’']t|never) lose(?: any money| anything| money)?|nothing was (?:lost|debited))\b",
    re.I,
)
LOSS_EVENT = re.compile(r'\b(?:lost|loss|debited|deducted|transferred|paid|withdrawn|stole|stolen|scammed me of)\b', re.I)
NON_LOSS_EVENT = re.compile(r'\b(?:requested|asked for|quoted|demanded|would (?:pay|lose)|(?:did not|never) (?:pay|transfer))\b', re.I)
MONEY = re.compile(r'(?:₹|\brs\.?|\binr)\s*(\d[\d,]*(?:\.\d{1,2})?)|(\d[\d,]*(?:\.\d{1,2})?)\s*(?:rupees|inr)\b', re.I)


def loss_amount(text, pending, correction, previous):
    # Never store one component of a list as the entire loss.
    if loss_review.is_sequence(text):
        return None
    expanded = scaled_money.expand(text)
    if expanded is None:
        return None
    if expanded != text:
        if previous or localized.uncertain(localized.normalized(text)):
            return None
        # A scale alone does not imply that a loss occurred.
        if pending == "financialLoss" and re.fullmatch(r"₹[0-9]+[.!]?", expanded.strip()):
            return float(expanded.strip().strip("₹.!"))
        if not re.search(r"\b(?:i lost|we lost|my loss (?:was|is)) ₹|₹[0-9]+ (?:was debited|was stolen|pochu|இழந்தேன்|போனது|izhandhen)", expanded, re.I):
            return None
        text = expanded
    if NO_LOSS.search(text):
        # Denying a particular amount does not establish zero total loss.
        return 0 if not MONEY.search(text) else None
    if NON_LOSS_EVENT.search(text):
        return None
    local_amount = localized.amount(text, pending)
    if local_amount is not None:
        return local_amount
    # Never retry a rejected local loss expression with the looser
    # pending-field parser (e.g. a malformed fractional amount).
    if re.search(r"இழந்த|போனது|பணம் போன|\b(?:pochu|izha\w*|roobai)\b",text,re.I):
        return None
    if localized.uncertain(localized.normalized(text)) and re.search(
        r"[\u0b80-\u0bff]|\b(?:illa|illai|theriyala|pochu|izha\w*)\b", text, re.I
    ):
        return None
    # Only bind an unmarked number to an explicit debit, never an ID or date.
    debit = re.search(r"\bunauthori[sz]ed debit (?:of )?(\d{1,7}(?:\.\d{1,2})?)(?=[.!]?(?:$|\s+(?:on|from|yesterday)\b))", text, re.I)
    if debit and not re.search(r"\b(?:no|not|never|if)\b|\?", text, re.I):
        return float(debit[1])
    explicit = re.search(r"\b(?:i lost|actual loss was) (?:₹|inr )?(\d{1,7})(?= in | to |[.!]?$)", text, re.I)
    if explicit and not re.search(r"\b(if|would|never|not)\b|\?", text, re.I):
        return float(explicit[1])
    matches = list(MONEY.finditer(text))
    if len(matches) == 1 and (LOSS_EVENT.search(text) or pending == 'financialLoss'
                              or (correction and previous)):
        return float(next(value for value in matches[0].groups() if value).replace(',', ''))
    if pending == 'financialLoss' and re.fullmatch(r'\d+(?:\.\d{1,2})?', text):
        return float(text)
    return None

# An institution name can contain an incident term. Mask only the service
# noun phrase for grammatical validation and keep the filtered source verbatim.
_SERVICE_UNIT = re.compile(
    r"\b(?:anti[- ]?)?(?:fraud|scam) (?:prevention |response |control )?"
    r"(?:desk|unit|department|team|cell|division|office|helpline|hotline)\b"
    r"|மோசடி\s+(?:தடுப்பு\s+)?(?:பிரிவ|அலுவலக|மைய)",
    re.IGNORECASE,
)


def reported_service_contact(text):
    from app.agent.semantics import action_status

    if not _SERVICE_UNIT.search(text) or not re.search(
        r"\b(?:contact(?:ed)?|call(?:ed)?|phoned|notified|alerted|informed)\b|தொடர்பு|அழைத்த|அறிவித்த",text,re.IGNORECASE
    ):
        return False
    return action_status(_SERVICE_UNIT.sub("support", text).casefold()) == "completed"


class Extractor:
    def extract(self, text, context, message_id):
        result = {}
        def put(key, value):
            # Only verbatim replies to the corresponding question are testimony.
            direct = pending == key and (
                (key in {'occurredAt', 'platform'} and isinstance(value, str)
                 and value.casefold() == text.strip().casefold())
                or (key == 'actionsTaken' and value in ([], [text]))
            )
            result[key] = Fact(value, AnswerStatus.PROVIDED, message_id, direct)
        pending = context.pending_question
        correction = bool(re.search(r'\b(actually|correction|correct that|instead|it was)\b', text, re.I))
        if re.fullmatch(r"skip|unknown|not sure|i don[’']?t know|i don[’']?t have one", text.strip(), re.I):
            if pending and pending != 'category':
                result[pending] = Fact(None, AnswerStatus.SKIPPED if text.lower() == 'skip' else AnswerStatus.UNKNOWN, message_id)
            return result
        value = loss_amount(text, pending, correction, 'financialLoss' in context.facts)
        if value is not None and 0 <= value <= 100_000_000:
            put('financialLoss', {'amount': value, 'currency': 'INR'})
        for field, detail in localized.details(text).items():
            put(field, detail)
        today = datetime.now(ZoneInfo('Asia/Kolkata')).date()
        if re.search(r'\byesterday\b', text, re.I): put('occurredAt', str(today - timedelta(days=1)))
        elif re.search(r'\btoday\b', text, re.I): put('occurredAt', str(today))
        else:
            match = re.search(r'\b\d{4}-\d{2}-\d{2}\b', text)
            if match:
                try:
                    date = datetime.strptime(match[0], '%Y-%m-%d').date()
                    if date <= today: put('occurredAt', str(date))
                except ValueError: pass
        approximate = re.search(r"\b(?:last (?:week|month|night)|(?:a|\d{1,2}) days? ago)\b", text, re.I)
        if approximate and 'occurredAt' not in result:
            put('occurredAt', approximate[0])
        time = re.search(r'\b(morning|afternoon|evening|night|\d{1,2}(?::\d{2})?\s*(?:am|pm))\b', text, re.I)
        if time: put('timeApprox', time[0])
        if re.search(r"\bgpay\b", text, re.I):
            put("platform", "Google Pay")
        for platform in ['Instagram', 'Facebook', 'WhatsApp', 'Gmail', 'Outlook', 'Google Pay', 'PhonePe', 'Paytm']:
            if platform.lower() in text.lower():
                put('platform', platform)
                break
        if re.search(r'without my permission|unauthori[sz]ed', text, re.I): put('transactionAuthorized', False)
        if re.search(r'cannot (?:log in|access)|locked out|lost access', text, re.I): put('accountAccessible', False)
        if pending in {'transactionAuthorized', 'accountAccessible'} and re.fullmatch(r'yes|no', text, re.I):
            put(pending, text.lower() == 'yes')
        if re.fullmatch(r"I (?:have |already )?(?:filed|submitted) (?:a|my|an official) (?:cybercrime )?complaint[.! ]*", text, re.I):
            put('complaintSubmitted', True)
        elif re.fullmatch(r"I (?:have not|haven't|did not|didn't) (?:file|submit|filed|submitted) (?:a|my) complaint(?: yet)?[.! ]*", text, re.I):
            put('complaintSubmitted', False)
        from app.agent.semantics import action_status
        # The classifier's first-person suffix alone is insufficient for a write.
        # Present/progressive Tamil and deliberation must not imply completion.
        ongoing = re.search(r"கிறேன|கின்றேன|வேன்என்று|நினைத்த|விரும்ப|யோசி|முயல|போகிற", text)
        if not ongoing and (action_status(text.casefold()) == "completed" or reported_service_contact(text)):
            put('actionsTaken', [text])
        if pending in {'platform', 'suspects', 'actionsTaken', 'evidenceReferences', 'timeApprox'} and not correction and '[sensitive value removed]' not in text:
            if pending == 'suspects':
                identifier = re.search(r'https?://\S+|\b[\w.+-]+@[\w.-]+\b|(?<!\w)@\w+|\b\+?\d{7,12}\b', text)
                if identifier:
                    put(pending, [{'type': 'other', 'value': identifier[0]}])
            elif pending == 'actionsTaken':
                if re.fullmatch(r"nothing yet|none|nothing|no actions?",text,re.I):
                    put(pending, [])
            elif pending not in result: put(pending, text)
        return result
