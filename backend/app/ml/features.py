"""Shared training and inference text representation, with no corpus downloads."""
import unicodedata

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import FeatureUnion


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).casefold().replace("’", "'")
    return " ".join(text.split())


def features(include_char: bool) -> FeatureUnion:
    words = TfidfVectorizer(preprocessor=normalize, ngram_range=(1, 2),
                            token_pattern=r"(?u)\b\w+(?:'\w+)?\b", sublinear_tf=True)
    parts = [("words", words)]
    if include_char:
        parts.append(("characters", TfidfVectorizer(
            preprocessor=normalize, analyzer="char_wb", ngram_range=(3, 5),
            sublinear_tf=True)))
    return FeatureUnion(parts)
