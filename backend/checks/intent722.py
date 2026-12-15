"""Validate or score the frozen second remediation challenge."""
from checks.intent721 import ROOT, check

FINAL = ROOT / "intent722_final.psv"
SHA = "e726b713c56022264fdcb0b86d28a65183308ef9794f0507b879397ef01a319d"

if __name__ == "__main__":
    check(FINAL, SHA, ("intent721_final.psv", "intent721_guard_browser.txt"))
