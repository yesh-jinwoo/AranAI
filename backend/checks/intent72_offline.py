"""Paired synthetic HTTP cases for the isolated generator-disabled server."""

import json
import time
from pathlib import Path
from uuid import uuid4

import httpx

SCENARIOS = Path(__file__).with_name("intent72_browser.txt").read_text().splitlines()
SCENARIOS.extend(
    [
        "Show my report|Aprom?",
        "I lost ₹5000 in UPI fraud.|Actually, it was 4200, not 5000. Can you prepare my report?",
        "My GPay account had an unauthorized debit of 6800.|Oops, the amount should be 2750.|Which sum did I report?",
        "Please explain how to register a complaint.|Is there a way to follow its progress?|Repeat the last answer in Tamil.",
        "What proof from the seller chat is worth keeping?",
        "Someone accessed Gmail on Monday and Instagram on Tuesday.|Which of these came earlier?",
        "My email was compromised.|I already called the bank.",
    ]
)


def main():
    for i, case in enumerate(SCENARIOS):
        if i == 16:
            time.sleep(61)  # Respect the session creation limit.
        with httpx.Client(
            base_url="http://127.0.0.1:8001/api/v1/", timeout=60
        ) as client:
            key = (
                client.post("incidents", json={"source": "web"})
                .raise_for_status()
                .json()["id"]
            )
            for question in case.split("|"):
                start = time.monotonic()
                response = client.post(
                    f"incidents/{key}/messages",
                    json={"content": question, "clientMessageId": uuid4().hex},
                ).raise_for_status()
                data = response.json()
                print(
                    json.dumps(
                        {
                            "case": chr(65 + i),
                            "question": question,
                            "seconds": round(time.monotonic() - start, 3),
                            "answers": [
                                (m.get("generation"), m["content"])
                                for m in data["messages"]
                            ],
                            "next": data["nextField"],
                            "loss": data["incidentPatch"]["financialLoss"]["value"],
                        },
                        ensure_ascii=False,
                    ),
                    flush=True,
                )


if __name__ == "__main__":
    main()
