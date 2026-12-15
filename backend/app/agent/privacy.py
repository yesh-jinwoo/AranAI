"""Best-effort secret removal; never a guarantee of detecting every secret."""
import re
from app.core.privacy import _PATTERNS, security_text

PATTERNS = (*_PATTERNS,
    re.compile(r"""\b(?:my|the)\s+(?:password|passcode)\s+(?:["'][^"'\r\n]+["']|(?!(?:is|was|has|had|got|reset|changed|compromised|leaked|stolen|hacked|manager|policy|requirements)\b)\S+)""", re.I),
    re.compile(r'\b(?:authentication token|access token|refresh token|recovery code|api key|bearer)\b\s*(?:is|was|:|=)?\s*[\w./+\-=]{4,}', re.I),
    re.compile(r'\beyJ[\w-]+\.[\w-]+\.[\w-]+\b'),
)

def sanitize(text: str) -> tuple[str, bool]:
    stripped = security_text(text)
    # Closed action grammar only. Never exempt a sentence with extra values.
    if re.fullmatch(
        r"I (?:reset|changed) my password (?:today|yesterday|last night)[.!]?",
        text, re.IGNORECASE,
    ):
        return text, False
    clean = stripped
    for pattern in PATTERNS:
        clean = pattern.sub('[sensitive value removed]', clean)
    if clean != stripped:
        return clean, True
    return text, False

def sanitize_tree(value):
    if isinstance(value, str):
        return sanitize(value)[0]
    if isinstance(value, list):
        return [sanitize_tree(item) for item in value]
    if isinstance(value, dict):
        return {key: sanitize_tree(item) for key, item in value.items()}
    return value
