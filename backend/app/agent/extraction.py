import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from app.agent.contracts import Fact, AnswerStatus

NO_LOSS = re.compile(
    r"\b(?:no (?:financial )?loss|no money (?:was )?lost|(?:did not|didn[’']t|never) lose(?: any money| anything| money)?|nothing was (?:lost|debited))\b",
    re.I,
)
LOSS_EVENT = re.compile(r'\b(?:lost|loss|debited|deducted|transferred|paid|withdrawn|stole|stolen)\b', re.I)
NON_LOSS_EVENT = re.compile(r'\b(?:requested|asked for|quoted|demanded|would (?:pay|lose)|(?:did not|never) (?:pay|transfer))\b', re.I)
MONEY = re.compile(r'(?:₹|\brs\.?|\binr)\s*(\d[\d,]*(?:\.\d{1,2})?)|(\d[\d,]*(?:\.\d{1,2})?)\s*(?:rupees|inr)\b', re.I)


def loss_amount(text, pending, correction, previous):
    if NO_LOSS.search(text):
        # Denying a particular amount does not establish zero total loss.
        return 0 if not MONEY.search(text) else None
    if NON_LOSS_EVENT.search(text):
        return None
    matches = list(MONEY.finditer(text))
    if len(matches) == 1 and (LOSS_EVENT.search(text) or pending == 'financialLoss'
                              or (correction and previous)):
        return float(next(value for value in matches[0].groups() if value).replace(',', ''))
    if pending == 'financialLoss' and re.fullmatch(r'\d+(?:\.\d{1,2})?', text):
        return float(text)
    return None

class Extractor:
    def extract(self, text, context, message_id):
        result = {}
        def put(key, value):
            result[key] = Fact(value, AnswerStatus.PROVIDED, message_id)
        pending = context.pending_question
        correction = bool(re.search(r'\b(actually|correction|correct that|instead|it was)\b', text, re.I))
        if re.fullmatch(r"skip|unknown|not sure|i don[’']?t know|i don[’']?t have one", text.strip(), re.I):
            if pending and pending != 'category':
                result[pending] = Fact(None, AnswerStatus.SKIPPED if text.lower() == 'skip' else AnswerStatus.UNKNOWN, message_id)
            return result
        value = loss_amount(text, pending, correction, 'financialLoss' in context.facts)
        if value is not None and 0 <= value <= 100_000_000:
            put('financialLoss', {'amount': value, 'currency': 'INR'})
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
        if re.search(r'called (?:my |the )?bank|blocked (?:my |the )?card|changed (?:my )?password', text, re.I):
            put('actionsTaken', [text])
        if pending in {'platform', 'suspects', 'actionsTaken', 'evidenceReferences', 'timeApprox'} and not correction and '[sensitive value removed]' not in text:
            if pending == 'suspects':
                identifier = re.search(r'https?://\S+|\b[\w.+-]+@[\w.-]+\b|(?<!\w)@\w+|\b\+?\d{7,12}\b', text)
                if identifier:
                    put(pending, [{'type': 'other', 'value': identifier[0]}])
            elif pending == 'actionsTaken': put(pending, [text])
            else: put(pending, text)
        return result
