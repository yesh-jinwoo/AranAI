"""Verify the synthetic challenge partitions before scoring. Run from backend."""

import hashlib
import re
import sys
import unicodedata
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer

from checks.intent72 import evaluate

ROOT = Path(__file__).parent
FINAL = ROOT / "intent721_final.psv"
SHA = "28d6ed51b0ec6f7ee28d58e338e929d373dc836ac53d1a7e0168ee6ffde477a4"


def read(name):
    return [
        q
        for line in (ROOT / name).read_text().splitlines()
        for q in line.split("|")[2 if name.endswith(".psv") else 0 :]
    ]


def normalize(q):
    return re.sub(
        r"\d+",
        "#",
        "".join(
            x
            for x in unicodedata.normalize("NFC", q.casefold())
            if unicodedata.category(x)[0] in "LMN"
        ),
    )


def check(final=FINAL, digest_expected=SHA, extra=()):
    seen = [
        q
        for file in (
            "intent72.psv",
            "intent721_dev.psv",
            "intent72_browser.txt",
            "intent721_browser.txt",
            *extra,
        )
        for q in read(file)
    ]
    new = read(final.name)
    assert len(new) == 300
    corpus = list(map(normalize, new + seen))
    tf = TfidfVectorizer(analyzer="char", ngram_range=(3, 5)).fit_transform(corpus)
    scores = (tf[: len(new)] @ tf.T).toarray()
    for i, row in enumerate(scores):
        row[i] = 0
        for j in (row >= 0.84).nonzero()[0]:
            print(i // 3 + 1, new[i], (new + seen)[j], row[j])
    print(
        "Overlap check",
        len(new),
        "fresh vs",
        len(seen),
        "development and diagnostic turns. Maximum cosine within fresh",
        round(scores[:, : len(new)].max(), 4),
        "across",
        round(scores[:, len(new) :].max(), 4),
    )
    assert (
        scores.max() < 0.84
        and len(set(corpus[:300])) == 300
        and not set(corpus[:300]).intersection(corpus[300:])
    )
    digest = hashlib.sha256(final.read_bytes()).hexdigest()
    print("SHA-256", digest)
    if "--score" in sys.argv:
        if digest != digest_expected:
            raise ValueError("Frozen benchmark changed")
        evaluate(False, final)


if __name__ == "__main__":
    check()
