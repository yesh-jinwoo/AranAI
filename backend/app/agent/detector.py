import re
from app.agent.contracts import CategorySuggestion

CATEGORIES = {
    'upi_fraud': 'UPI / Payment Fraud', 'financial_fraud': 'Online Financial Fraud',
    'phishing': 'Phishing / Scam Email', 'social_media_hacking': 'Social Media Account Hacking',
    'email_hacking': 'Email Account Hacking', 'identity_theft': 'Identity Theft',
    'online_harassment': 'Online Harassment', 'cyberstalking': 'Cyberstalking',
    'fake_website': 'Fake Website / Scam Link', 'other': 'Other Digital Crime',
}
SIGNALS = {
    'upi_fraud': r'\b(upi|collect request|qr code)\b',
    'financial_fraud': r'\b(unauthori[sz]ed transaction|card fraud|investment scam|bank fraud)\b',
    'phishing': r'\b(phishing|suspicious email|fake email|verification link)\b',
    'social_media_hacking': r'\b(instagram|facebook|whatsapp|social media)\b.*\b(hack\w*|access\w*|compromis\w*)\b|\bhack\w*\b.*\b(instagram|facebook|social media)\b',
    'email_hacking': r'\b(gmail|outlook|email account)\b.*\b(hack\w*|access\w*|compromis\w*)\b|\bhack\w*\b.*\b(gmail|email account)\b',
    'identity_theft': r'\b(identity theft|misusing my|impersonating me|stolen identity|fake profile)\b',
    'online_harassment': r'\b(harass\w*|threat\w*|blackmail\w*|abusive)\b',
    'cyberstalking': r'\b(stalking|tracking me)\b',
    'fake_website': r'\b(fake website|shopping fraud|fake shopping|order never arrived|fake site)\b',
    'other': r'\b(other cybercrime|other digital crime|ransomware|malware)\b',
}

class RuleDetector:
    def detect(self, text: str) -> CategorySuggestion:
        candidates = tuple(code for code, pattern in SIGNALS.items() if re.search(pattern, text, re.I))
        return CategorySuggestion(candidates, ('Provisional keyword-based suggestion; please confirm.',))
