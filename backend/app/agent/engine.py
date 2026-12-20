from dataclasses import asdict
import re
from app.agent.contracts import Context, Fact, AnswerStatus, State, CategorySuggestion
from app.agent.state import transition
from app.agent.detector import RuleDetector, CATEGORIES
from app.agent.extraction import Extractor
from app.agent.intent import explicit_category, nonincident_intent
from app.agent.questions import missing, QUESTIONS
from app.agent.privacy import sanitize_tree

def restore(data):
    return Context(last_suggestion=data.get('last_suggestion', {}), corrected_fields=data.get('corrected_fields',[])[:8], preferred_language=data.get('preferred_language'), language=data.get('language','en'), last_topics=data.get('last_topics',[])[:6], state=State(data.get('state', State.NEW)),
        facts={k: Fact(sanitize_tree(v['value']), AnswerStatus(v['status']), v['source_message_id'], v.get('direct_answer') is True) for k,v in data.get('facts', {}).items()},
        category=data.get('category'), category_confirmed=data.get('category_confirmed', False),
        category_method=data.get('category_method', 'deterministic_rules'),
        category_confidence=data.get('category_confidence'),
        pending_question=data.get('pending_question'), asked_questions=data.get('asked_questions', []),
        guidance_given=set(data.get('guidance_given', [])))

def snapshot(context):
    data = asdict(context)
    data['guidance_given'] = sorted(context.guidance_given)
    return data

class Engine:
    def __init__(self, detector=None, extractor=None):
        self.detector = detector or RuleDetector()
        self.extractor = extractor or Extractor()

    def turn(self, context, text, message_id, confirm=None):
        notices = []
        if context.state == State.NEW: transition(context, State.IDENTIFY)
        explicit_change = re.match(r'\s*(?:(?:actually|no|wait|sorry)[,;\s]+)?(?:change|correct|switch)\s+(?:the\s+)?category\b', text, re.I)
        is_confirmation = text.lower().strip() in {'yes', 'correct', 'yes, that’s right', 'no', 'no, it’s different'}
        identify = explicit_change or not context.category
        field_answer = re.fullmatch(
            r"(?:skip|unknown|not sure|yesterday(?: evening)?|today|\d+[.,\d]*\s*(?:rupees|rs)?)",
            text.strip(), re.I)
        if context.pending_question and field_answer:
            identify = False
        # A direct answer to our own question is the user's choice, even if the ML
        # probability for the bare label is small.
        if not confirm and (context.pending_question == 'category' or explicit_change):
            answer = text[explicit_change.end():].strip() if explicit_change else text
            confirm = explicit_category(re.sub(r'^to\s+', '', answer, flags=re.I))
        scope = nonincident_intent(text) if identify and not confirm else None
        detected = CategorySuggestion(())
        if identify and text.strip() and not is_confirmation and not confirm and not scope:
            from app.agent.diagnostics import record
            record(classification=True)
            if isinstance(self.detector, RuleDetector):
                record(prediction="rules", fallback="no_trained_detector")
            detected = self.detector.detect(text)
        # A short, unrecognized opening can request clarification without
        # becoming the permanent narrative. Never use later field answers.
        if (text and not scope and not confirm and not is_confirmation
                and context.pending_question in {None, 'category', 'description'}
                and 'description' not in context.facts
                and (detected.candidates or not re.fullmatch(r'[a-zA-Z]{1,6}[.!?]*', text.strip()))
                and not field_answer):
            context.facts['description'] = Fact(text, AnswerStatus.PROVIDED, message_id)
        if confirm:
            if confirm != context.category:
                context.category_method, context.category_confidence = 'user', None
            context.category, context.category_confirmed = confirm, True
        elif context.category and not context.category_confirmed and text.lower().strip() in {'yes', 'yes, that’s right', 'correct'}:
            context.category_confirmed = True
        elif text.lower().strip() in {'no', 'no, it’s different'} and context.pending_question == 'category':
            context.category, context.category_confirmed = None, False
            context.category_confidence = None
        elif len(detected.candidates) == 1 and detected.candidates[0] != context.category and (
            not context.category_confirmed or explicit_change
        ):
            context.category, context.category_confirmed = detected.candidates[0], False
            context.category_method, context.category_confidence = detected.method, detected.confidence
            context.last_suggestion = {"code": context.category, "method": detected.method,
                                       "confidence": detected.confidence, "version": getattr(self.detector, "version", None)}
            context.facts.pop('category', None)
        elif len(detected.candidates) > 1 and not context.category_confirmed:
            context.category = None
            context.category_confidence = None
            notices.append('Several categories may apply. Please clarify which incident you want to report first.')
        extracted = {} if scope else self.extractor.extract(text, context, message_id)
        if scope == 'mistaken_payment':
            notices.append('You described initiating a mistaken payment. Contact your payment provider about the transfer. If anyone deceived you or made a separate payment without your permission, please describe what happened.')
        elif scope == 'general_question':
            notices.append('Are you asking a general question, or did something happen to you? If there was an incident, please describe it.')
        context.facts.update(extracted)
        if context.category_confirmed and (
            'category' not in context.facts or context.facts['category'].value !=
            {'code': context.category, 'label': CATEGORIES[context.category]}
        ):
            context.facts['category'] = Fact({'code': context.category, 'label': CATEGORIES[context.category]}, AnswerStatus.PROVIDED, message_id)
        risk = 'financial' if any(x in text.lower() for x in ['money', 'upi', 'transferred', 'rupees', '₹']) else None
        if 'financialLoss' in extracted and extracted['financialLoss'].value and extracted['financialLoss'].value.get('amount'):
            risk = 'financial'
        if context.category in {'upi_fraud', 'financial_fraud', 'fake_website'}: risk = 'financial'
        if risk and not scope and risk not in context.guidance_given:
            notices.append('Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account.')
            context.guidance_given.add(risk)
        danger = re.search(r'\b(threat\w*|blackmail\w*|stalk\w*)\b', text, re.I)
        if not scope and (danger or context.category in {'online_harassment', 'cyberstalking'}) and 'danger' not in context.guidance_given:
            notices.append('If you face immediate danger, contact local emergency services. Preserve threatening messages and avoid engaging with the sender.')
            context.guidance_given.add('danger')
        account_risk = re.search(r'\b(phishing|account hacked|suspicious link)\b', text, re.I)
        if not scope and (account_risk or context.category in {'email_hacking', 'social_media_hacking', 'phishing'}) and 'account' not in context.guidance_given:
            notices.append('Use the provider’s official recovery flow from a trusted device, review active sessions, and enable multi-factor authentication. Avoid suspicious links.')
            context.guidance_given.add('account')
        gaps = missing(context)
        context.pending_question = gaps[0] if gaps else None
        if gaps:
            transition(context, State.COLLECT if context.category_confirmed else State.CLARIFY)
            question = QUESTIONS[gaps[0]]
            if gaps[0] == 'category' and context.category:
                question = f'This may fit {CATEGORIES[context.category]}. Please confirm or change the category.'
            if not scope:
                notices.append(question)
            context.asked_questions.append(gaps[0])
            context.asked_questions = context.asked_questions[-100:]
        else:
            transition(context, State.READY)
            notices.append('Your details are ready for review. Keep original evidence with timestamps and mask secrets in any copies. Review or correct the details; no complaint has been submitted. Open the report to review and confirm it before saving a PDF.')
        return notices
