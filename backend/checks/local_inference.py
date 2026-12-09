"""Run inside the ARAN backend container. Synthetic CPU benchmark, no private input."""

import json
from os import getenv
from time import monotonic
from urllib.request import Request, urlopen

for sample in (
    "Explain how to keep a receipt in one short sentence.",
    "ரசீதைப் பாதுகாப்பது பற்றி ஒரு வாக்கியம் எழுதுங்கள்.",
    "Tanglish-la receipt epdi save panradhu? One sentence.",
):
    start = monotonic()
    payload = {
        "model": getenv("OLLAMA_MODEL", "qwen3:4b-instruct"),
        "messages": [{"role": "user", "content": sample}],
        "options": {
            "num_ctx": 2048,
            "num_predict": 64,
            "num_thread": 4,
            "temperature": 0,
        },
        "stream": True,
    }
    req = Request(
        getenv("OLLAMA_URL", "http://ollama:11434") + "/api/chat",
        data=json.dumps(payload).encode(),
    )
    first = None
    with urlopen(req, timeout=120) as response:
        for raw in response:
            event = json.loads(raw)
            if event.get("error"):
                raise RuntimeError(event["error"])
            if event["message"]["content"] and first is None:
                first = monotonic() - start
            if event["done"]:
                print(
                    json.dumps(
                        dict(
                            load_s=event["load_duration"] / 1e9,
                            first_token_s=first,
                            tokens_s=event["eval_count"] * 1e9 / event["eval_duration"],
                            total_s=monotonic() - start,
                        )
                    ),
                    flush=True,
                )
