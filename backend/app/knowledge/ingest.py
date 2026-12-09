"""Operator-only local ingestion. No URL is fetched by the application."""

import argparse
import hashlib
import json
import re
import textwrap
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

from sqlalchemy import delete
from sqlalchemy.orm import Session
from app.knowledge.models import Section, Source

CATALOG = Path(__file__).with_name("catalog.json")
HOSTS = frozenset(
    (
        "cybercrime.gov.in",
        "www.cybercrime.gov.in",
        "www.pib.gov.in",
        "www.npci.org.in",
        "upload.indiacode.nic.in",
        "www.esafety.gov.au",
        "www.rbi.org.in",
        "mha.gov.in",
        "www.cert-in.org.in",
        "support.google.com",
        "about.fb.com",
        "support.microsoft.com",
        "consumer.ftc.gov",
        "www.instagram.com",
    )
)


def approved_url(url):
    parts = urlsplit(url)
    return (
        parts.scheme == "https"
        and parts.netloc in HOSTS
        and not any(c.isspace() for c in url)
    )


class TextOnly(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "nav", "header", "footer"}:
            self.hidden += 1
        elif not self.hidden and tag in {"h1", "h2", "h3"}:
            self.parts.append("\n## ")

    def handle_endtag(self, tag):
        if tag in {"script", "style", "nav", "header", "footer"}:
            self.hidden = max(0, self.hidden - 1)
        if tag in {"p", "h1", "h2", "h3", "li"}:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def reviewed_text(path):
    if path.stat().st_size > 2_000_000:
        raise ValueError("Reviewed document exceeds size limit")
    if path.suffix == ".pdf":
        from pypdf import PdfReader

        pdf = PdfReader(path)
        if pdf.is_encrypted or len(pdf.pages) > 32:
            raise ValueError("Unsupported reviewed PDF")
        pages = [(p.extract_text() or "").splitlines() for p in pdf.pages]
        # Drop only identical running headers/footers shared by all pages.
        first = len(pages) > 1 and all(
            lines and lines[0] == pages[0][0] for lines in pages
        )
        last = len(pages) > 1 and all(
            len(lines) > 1 and lines[-1] == pages[0][-1] for lines in pages
        )
        return "\n".join(
            "## Page "
            + str(i)
            + "\n"
            + "\n".join(lines[int(first) : -1 if last else None])
            for i, lines in enumerate(pages, 1)
        )
    if path.suffix in {".txt", ".md"}:
        return path.read_text("utf-8")
    if path.suffix == ".html":
        parser = TextOnly()
        parser.feed(path.read_text("utf-8"))
        return "".join(parser.parts)
    raise ValueError("Unsupported reviewed document")


def reviewed_sections(section):
    """Preserve headings and prefer paragraph/word boundaries for long excerpts."""
    heading = section["heading"]
    lines = []

    def emit():
        body = " ".join(" ".join(lines).split())
        for chunk in textwrap.wrap(
            body, width=2200, break_long_words=False, break_on_hyphens=False
        ):
            if len(chunk) > 2500:
                raise ValueError("Reviewed section contains an oversized token")
            yield {**section, "heading": heading, "body": chunk}

    for line in section["body"].splitlines():
        if match := re.match(r"^#{1,6}\s+(.+)$", line.strip()):
            yield from emit()
            lines.clear()
            heading = match[1][:180]
        elif line.strip():
            lines.append(line)
        elif lines:
            yield from emit()
            lines.clear()
    yield from emit()


def ingest(db, records, *, manual=False):
    for record in records:
        if not approved_url(record["url"]):
            raise ValueError("Unapproved publisher URL")
        digest = hashlib.sha256(
            json.dumps(record, sort_keys=True, ensure_ascii=False).encode()
        ).hexdigest()
        source = db.get(Source, record["id"])
        if source and source.metadata_json.get("manual") and not manual:
            continue
        if source and source.checksum == digest:
            continue  # Explicit deactivation survives repeat imports.
        verified = date.fromisoformat(record["verified"])
        if verified > date.today():
            raise ValueError("Invalid verification date")
        source = source or Source(id=record["id"], active=True)
        source.title, source.url, source.publisher = (
            record["title"],
            record["url"],
            record["publisher"],
        )
        source.checksum, source.verified = digest, verified
        source.metadata_json = {
            k: record[k]
            for k in ("published", "retrieved", "usage", "language", "jurisdiction")
        }
        if manual:
            source.metadata_json = {**source.metadata_json, "manual": True}
        db.add(source)
        db.flush()
        db.execute(delete(Section).where(Section.source_id == source.id))
        seen = set()
        sections = [
            piece
            for section in record["sections"]
            for piece in reviewed_sections(section)
        ]
        if not sections:
            raise ValueError("Empty reviewed document")
        for n, section in enumerate(sections):
            body = " ".join(section["body"].split())
            if not body or len(body) > 2500:
                raise ValueError("Review and split overly long or empty sections")
            if any(
                not approved_url(u.rstrip(".,)"))
                for u in re.findall(r"https?://\S+", body)
            ):
                raise ValueError("Unapproved guidance link")
            if body in seen:
                continue
            seen.add(body)
            db.add(
                Section(
                    id=f"{source.id}-{n}",
                    source_id=source.id,
                    **{
                        **section,
                        "body": body,
                        "terms": " ".join(
                            [
                                section["topic"],
                                section["terms"],
                                section["heading"],
                                body,
                            ]
                        ),
                    },
                )
            )


def main():
    from app.core.config import get_settings
    from app.db.session import configure_database, get_engine

    parser = argparse.ArgumentParser()
    parser.add_argument(
        "action", choices=["sync", "disable", "enable", "inspect", "import", "verify"]
    )
    parser.add_argument("--source")
    parser.add_argument("--file", type=Path)
    parser.add_argument("--section", type=int, default=0)
    parser.add_argument("--verified", type=date.fromisoformat)
    args = parser.parse_args()
    if args.action == "verify":
        from app.knowledge.verify import verify

        records = json.loads(CATALOG.read_text())
        for record in records:
            if args.source and record["id"] != args.source:
                continue
            try:
                print(record["id"], verify(record["url"]))
            except (OSError, ValueError):
                print(record["id"], "unavailable")
        return
    configure_database(get_settings().database_url)
    records = json.loads(CATALOG.read_text())
    with Session(get_engine()) as db, db.begin():
        if args.action == "sync":
            ingest(db, records)
        elif args.action == "import":
            record = next(r for r in records if r["id"] == args.source)
            if not args.file or not args.verified or args.section < 0:
                parser.error("Supply a reviewed file, section and verification date")
            record["sections"][args.section]["body"] = reviewed_text(args.file)
            record["verified"] = args.verified.isoformat()
            ingest(db, [record], manual=True)
        elif args.action == "inspect":
            for row in db.query(Source).order_by(Source.id):
                print(row.id, row.verified, row.active, row.checksum, row.url)
        else:
            source = db.get(Source, args.source)
            if source is None:
                parser.error("Unknown source")
            source.active = args.action == "enable"


if __name__ == "__main__":
    main()
