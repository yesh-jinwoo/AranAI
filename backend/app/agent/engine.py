from dataclasses import asdict
from app.agent.contracts import Context, Fact, AnswerStatus, State
from app.agent.state import transition
from app.agent.detector import RuleDetector, CATEGORIES
from app.agent.extraction import Extractor
from app.agent.questions import missing, QUESTIONS

def restore(data):
    return Context(state=State(data.get('state', State.NEW)),
        facts={k: Fact(v['value'], AnswerStatus(v['status']), v['source_message_id']) for k,v in data.get('facts', {}).items()},
        category=data.get('category'), category_confirmed=data.get('category_confirmed', False),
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
        if text and 'description' not in context.facts:
            context.facts['description'] = Fact(text, AnswerStatus.PROVIDED, message_id)
        detected = self.detector.detect(text)
        if confirm:
            context.category, context.category_confirmed = confirm, True
        elif context.category and not context.category_confirmed and text.lower().strip() in {'yes', 'yes, that’s right', 'correct'}:
            context.category_confirmed = True
        elif text.lower().strip() in {'no', 'no, it’s different'} and context.pending_question == 'category':
            context.category, context.category_confirmed = None, False
        elif len(detected.candidates) == 1 and detected.candidates[0] != context.category:
            context.category, context.category_confirmed = detected.candidates[0], False
        elif len(detected.candidates) > 1:
            notices.append('Several categories may apply. Please clarify which incident you want to report first.')
        context.facts.update(self.extractor.extract(text, context, message_id))
        if context.category_confirmed:
            context.facts['category'] = Fact({'code': context.category, 'label': CATEGORIES[context.category]}, AnswerStatus.PROVIDED, message_id)
        risk = 'financial' if any(x in text.lower() for x in ['money', 'upi', 'transferred', 'rupees', '₹']) else None
        if context.category in {'upi_fraud', 'financial_fraud', 'fake_website'}: risk = 'financial'
        if risk and risk not in context.guidance_given:
            notices.append('Contact your bank or payment provider immediately using its official channel. Do not share OTPs, PINs or passwords. Do not wait for a report to protect your account.')
            context.guidance_given.add(risk)
        if context.category in {'online_harassment', 'cyberstalking'} and 'danger' not in context.guidance_given:
            notices.append('If you face immediate danger, contact local emergency services. Preserve threatening messages and avoid engaging with the sender.')
            context.guidance_given.add('danger')
        if context.category in {'email_hacking', 'social_media_hacking', 'phishing'} and 'account' not in context.guidance_given:
            notices.append('Use the provider’s official recovery flow from a trusted device, review active sessions, and enable multi-factor authentication. Avoid suspicious links.')
            context.guidance_given.add('account')
        gaps = missing(context)
        context.pending_question = gaps[0] if gaps else None
        if gaps:
            transition(context, State.COLLECT if context.category_confirmed else State.CLARIFY)
            question = QUESTIONS[gaps[0]]
            if gaps[0] == 'category' and context.category:
                question = f'This may fit {CATEGORIES[context.category]}. This is a rule-based suggestion. Please confirm or change the category.'
            notices.append(question)
            context.asked_questions.append(gaps[0])
            context.asked_questions = context.asked_questions[-100:]
        else:
            transition(context, State.READY)
            notices.append('Your details are ready for review. Keep original evidence with timestamps and mask secrets in any copies. Review or correct the details; no complaint has been submitted. PDF generation is not available in this phase.')
        return notices
