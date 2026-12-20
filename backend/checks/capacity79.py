"""Two simultaneous synthetic users, or a single provider-outage probe."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from time import monotonic
from uuid import uuid4

from checks.recovery79 import request


def exercise(barrier, question):
    code, incident, cookie = request("incidents", {"source": "web"})
    assert code == 201 and cookie
    path = "incidents/" + incident["id"] + "/messages"
    barrier.wait(timeout=10)
    start = monotonic()
    status, body, _ = request(
        path,
        {"clientMessageId": uuid4().hex, "content": question, "pendingField": None},
        cookie,
        timeout=135,
    )
    assert status == 200, f"Unexpected HTTP status {status}"
    messages = body["messages"]
    answer = " ".join(m["content"] for m in messages)
    assert "https://cybercrime.gov.in/" in answer and "[ncrp]" in answer
    assert "Use 'applicable'" not in answer
    return round(monotonic() - start, 3), [m["generation"] for m in messages]


if __name__ == "__main__":
    args = argparse.ArgumentParser()
    args.add_argument("--outage", action="store_true")
    outage = args.parse_args().outage
    prompts = ["How can I track a cybercrime complaint?"]
    if not outage:
        prompts.append("How do I file a cybercrime complaint?")
    barrier = Barrier(len(prompts))
    with ThreadPoolExecutor(max_workers=len(prompts)) as pool:
        results = [pool.submit(exercise, barrier, q) for q in prompts]
        for result in results:
            seconds, labels = result.result()
            print(seconds, "s", labels)
            if outage:
                assert "ollama" not in labels
