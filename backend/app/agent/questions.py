QUESTIONS = {
    'description': 'Please describe what happened in your own words, without including any secrets.',
    'category': 'Which best describes the incident: payment fraud, phishing, social media account hacking, email account compromise, identity misuse, harassment, shopping fraud, or other cybercrime?',
    'occurredAt': 'Approximately when did this happen? You can say unknown or skip.',
    'financialLoss': 'How much money was lost in rupees? Say no loss, unknown, or skip. Do not share payment credentials.',
    'transactionAuthorized': 'Did you authorize the transaction? Say yes, no, or unknown.',
    'accountAccessible': 'Can you still access the affected account? Say yes, no, or unknown.',
    'platform': 'Which app, website, or service was involved?',
    'suspects': 'Do you have a suspect profile link, email, phone number, or UPI ID? You may skip; never share bank account numbers.',
    'actionsTaken': 'What protective actions have you already taken? You can say nothing yet.',
    'evidenceReferences': 'What evidence do you have, such as screenshots or transaction receipts? Describe it without sharing secrets; you may skip.',
}

def required(category):
    result = ['category', 'description', 'occurredAt', 'platform']
    if category in {'upi_fraud', 'financial_fraud', 'fake_website'}:
        result += ['financialLoss', 'transactionAuthorized']
    if category in {'email_hacking', 'social_media_hacking'}:
        result += ['accountAccessible']
    return result + ['suspects', 'actionsTaken', 'evidenceReferences']

def missing(context):
    return [key for key in required(context.category) if (key == 'category' and not context.category_confirmed) or (key != 'category' and not context.answered(key))]
