"""Run exclusively on the isolated aran79qa or aranrc rehearsal project. Never remove volumes."""

import json
import os
import ssl
import subprocess
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPSConnection
from pathlib import Path
from statistics import median
from time import monotonic, sleep

PROJECT = os.getenv("ARAN_DRILL_PROJECT", "aran79qa")
if PROJECT not in {"aran79qa", "aranrc"}:
    raise RuntimeError("Use an isolated rehearsal project")
DB = f"{PROJECT}-postgres-1"
API = f"{PROJECT}-backend-1"
TLS = ssl.create_default_context(
    cafile=str(Path(os.environ["ARAN_QA_TLS"]) / "local.crt")
)


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True).strip()


def request(path, data=None, cookie="", *, timeout=12):
    client = HTTPSConnection("localhost", 8443, context=TLS, timeout=timeout)
    try:
        headers = {
            "Origin": "https://localhost:8443",
            "Content-Type": "application/json",
            "Cookie": cookie,
        }
        client.request(
            "GET" if data is None else "POST",
            "/api/v1/" + path,
            None if data is None else json.dumps(data),
            headers,
        )
        res = client.getresponse()
        return (
            res.status,
            json.loads(res.read()),
            res.getheader("Set-Cookie", "").split(";")[0],
        )
    finally:
        client.close()


def await_ready():
    for _ in range(45):
        try:
            if request("health")[0] == 200:
                return
        except (OSError, ValueError):
            pass
        sleep(1)
    raise RuntimeError("QA health did not recover")


def drill():
    for name, service in ((DB, "postgres"), (API, "backend")):
        labels = json.loads(docker("inspect", "-f", "{{json .Config.Labels}}", name))
        if (
            labels["com.docker.compose.project"] != PROJECT
            or labels["com.docker.compose.service"] != service
            or docker("port", name)
        ):
            raise RuntimeError("Expected private QA services")
    status, item, cookie = request("incidents", {"source": "web"})
    assert status == 201 and cookie
    path = "incidents/" + item["id"] + "/messages"
    payload = {
        "clientMessageId": "qa79-restart-unique",
        "content": "I lost INR 8740 in a payment scam.",
        "pendingField": None,
    }
    status, first, _ = request(path, payload, cookie)
    assert status == 200
    start = monotonic()
    try:
        docker("stop", "--timeout", "20", DB)
        status, body, _ = request("health")
        assert status == 503 and body["error"]["code"] == "database_unavailable"
        assert set(body["error"]) == {"code", "message"}
        print("PASS database outage returned safe 503", flush=True)
    finally:
        docker("start", DB)
    await_ready()
    print(
        "PASS database recovered after",
        round(monotonic() - start, 3),
        "s including stop",
        flush=True,
    )
    docker("restart", API)
    await_ready()
    assert request(path, payload, cookie)[:2] == (200, first)
    assert request(path)[0] == 404
    print("PASS owner and idempotent reply survived restarts, anonymous lookup denied")

    def read(worker):
        start = monotonic()
        status, history, _ = request(path, cookie=cookie)
        retries = 0
        while PROJECT == "aranrc" and status == 429 and retries < 8:
            assert history["error"]["code"] == "rate_limited"
            sleep(0.25 + (worker % 4) * 0.06)
            retries += 1
            status, history, _ = request(path, cookie=cookie)
        assert (
            status == 200
            and sum(m["content"] == payload["content"] for m in history["items"]) == 1
        )
        return monotonic() - start, retries

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(read, range(40)))
        times = sorted(elapsed for elapsed, _ in results)
        print("Rate-limited attempts retried", sum(count for _, count in results))
    print(
        "PASS 40 history reads, 4 clients, median and p95 ms",
        round(median(times) * 1000, 1),
        round(times[37] * 1000, 1),
    )


if __name__ == "__main__":
    drill()
