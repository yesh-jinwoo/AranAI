import re
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from app.agent.contracts import Fact, AnswerStatus

class Extractor:
    def extract(self, text, context, message_id):
        result = {}
        def put(key, value):
            result[key] = Fact(value, AnswerStatus.PROVIDED, message_id)
        pending = context.pending_question
        correction = bool(re.search(r'\b(actually|correction|correct that|instead|it was)\b', text, re.I))
        if re.fullmatch(r"skip|unknown|not sure|i don[’']?t know", text.strip(), re.I):
            if pending and pending != 'category':
                result[pending] = Fact(None, AnswerStatus.SKIPPED if text.lower() == 'skip' else AnswerStatus.UNKNOWN, message_id)
            return result
        amount = re.search(r'(?:₹|rs\.?|inr)\s*([\d,]+(?:\.\d{1,2})?)|([\d,]+(?:\.\d{1,2})?)\s*(?:rupees|inr)', text, re.I)
        if not amount and (pending == 'financialLoss' or correction):
            amount = re.fullmatch(r'\s*(\d+(?:\.\d{1,2})?)\s*', text)
        if amount:
            value = float(next(x for x in amount.groups() if x).replace(',', ''))
            if 0 <= value <= 100_000_000:
                put('financialLoss', {'amount': value, 'currency': 'INR'})
        elif re.search(r'\b(no loss|no money lost)\b', text, re.I):
            put('financialLoss', {'amount': 0, 'currency': 'INR'})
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
        if re.search(r'called (?:my |the )?bank|blocked (?:my |the )?card|changed (?:my )?password', text, re.I):
            put('actionsTaken', [text])
        if pending in {'platform', 'suspects', 'actionsTaken', 'evidenceReferences', 'timeApprox'} and not correction and '[sensitive value removed]' not in text:
            if pending == 'suspects': put(pending, [{'type': 'other', 'value': text}])
            elif pending == 'actionsTaken': put(pending, [text])
            else: put(pending, text)
        return result
