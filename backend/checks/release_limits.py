"""Loopback only. Exercise throttling and explicit retry with the same message ID."""
from collections import Counter
from time import sleep
from uuid import uuid4

from checks.recovery79 import request


def main():
    clients = []
    for _ in range(2):
        status, incident, cookie = request("incidents", {"source": "web"})
        assert status == 201 and cookie
        clients.append(("incidents/" + incident["id"] + "/messages", cookie))
    counts = Counter()
    for _ in range(45):
        status, response, _ = request("health")
        counts[status] += 1
        if status == 429:
            assert response["error"]["code"] == "rate_limited"
        else:
            assert status == 200
    assert counts[429] and counts[200], "Expected both served and limited requests"
    pending = []
    for path, cookie in clients:
        data = {"content": "Which platform did I mention?", "clientMessageId": uuid4().hex}
        status, response, _ = request(path, data, cookie)
        if status == 429:
            assert response["error"]["code"] == "rate_limited"
            pending.append((path, data, cookie))
        else:
            assert status == 200
    # Allow a complete drain at the configured 8 requests/s before retrying.
    sleep(5)
    for path, data, cookie in pending:
        status, response, _ = request(path, data, cookie)
        assert status == 200 and response["messages"]
        assert request(path, data, cookie)[:2] == (200, response)
        history = request(path, cookie=cookie)[1]
        assert sum(m["role"] == "user" for m in history["items"]) == 1
    print("PASS burst", dict(counts), "limited messages successfully retried", len(pending))


if __name__ == "__main__":
    main()
