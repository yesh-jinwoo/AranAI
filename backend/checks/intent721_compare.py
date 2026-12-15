import resource
from pathlib import Path
from statistics import median
from time import perf_counter_ns

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.pipeline import make_pipeline
from sklearn.svm import LinearSVC

from checks.intent72 import context, recognize, sanitize


def data(filename):
    for line in Path("checks/" + filename + ".psv").read_text().splitlines():
        k, y, *qs = line.split("|")
        for q in qs:
            yield k, sanitize(q)[0], y.strip("!").split(",")[0]


dev = list(data("intent721_dev"))
for mode in ("existing", "svm"):
    if mode == "svm":
        train = list(data("intent72"))
        clf = make_pipeline(
            TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5)),
            LinearSVC(random_state=7),
        ).fit([q for _, q, _ in train], [y for _, _, y in train])
    times = []
    hits = 0
    for k, q, y in dev:
        ctx = context(k)
        t = perf_counter_ns()
        a = (
            recognize(q, ctx, previous=k == "portal").primary
            if mode == "existing"
            else clf.predict([q])[0]
        )
        times.append((perf_counter_ns() - t) / 1e6)
        hits += int(a == y)
        if mode == "existing" and a != y:
            print(q, y, a)
    print(
        mode,
        hits,
        len(dev),
        median(times),
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    )
