"""Inspect public catalogue metadata. Acquisition requires a pinned source in prepare.py."""
import json
from urllib.parse import urlencode
from urllib.request import urlopen


def main():
    for term in ("cybercrime", "banking77", "scam sms", "clinc"):
        args = urlencode({"search": term, "limit": 6})
        with urlopen("https://huggingface.co/api/datasets?" + args, timeout=20) as response:
            records = json.load(response)
        for record in records:
            licences = [tag for tag in record.get("tags", []) if tag.startswith("license:")]
            print(term, record["id"], ", ".join(licences) or "licence needs review", sep="\t")


if __name__ == "__main__":
    main()
