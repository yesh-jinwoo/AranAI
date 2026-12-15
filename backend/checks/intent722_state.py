"""Post-score verification of synthetic action, modality and amount writes."""

from checks.intent721_state import audit
from checks.intent722 import FINAL, SHA

if __name__ == "__main__":
    audit(
        final=FINAL,
        digest=SHA,
        targets={15: 1830, 16: 4126, 17: 2375, 18: 4602.75, 19: 2847, 20: 1940},
    )
