"""Reproducible small synthetic benchmark in an isolated PostgreSQL test schema."""

import io
import json
import os
import resource
import statistics as st
from pathlib import Path
from time import perf_counter
from uuid import uuid4
from urllib.parse import urlsplit
import httpx
from PIL import Image, ImageDraw, ImageFont
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session
from app.documents.process import analyze
from app.documents.worker import ocr
from app.knowledge.models import Source, Section
from app.knowledge.ingest import CATALOG, ingest
from app.knowledge.retrieval import retrieve

# Independently phrased acceptance probes with expected official publisher/source IDs.
LABELS = [
    ("UPI fraud what should I do?", "i4c"),
    ("a suspicious email pretending to be my bank", "ftc"),
    ("get my hacked Instagram back", "meta"),
    ("recover my Gmail", "google"),
    ("someone is impersonating me", "checklist"),
    ("blackmail threats", "erss"),
    ("fake shopping fraud", "i4c"),
    ("device held by ransomware", "cert"),
    ("which website should I visit to complain?", "ncrp"),
    ("complaint status", "ncrp"),
    ("என்ன ஆவணம் தேவை?", "checklist"),
    ("pugaar epdi", "ncrp"),
    ("my transfer went to the wrong person", "npci"),
    ("recover my Facebook", "metasupport"),
    ("recover hacked WhatsApp", "whatsapp"),
    ("Outlook locked out", "ms"),
    ("which law covers identity theft?", "indiacode"),
    ("what documents are needed?", "checklist"),
]
engine = create_engine(os.environ["TEST_DATABASE_URL"])
with Session(engine) as db:
    name = "aran_kb_eval_" + uuid4().hex
    db.execute(text("CREATE SCHEMA " + name))
    db.execute(text("SET LOCAL search_path TO " + name))
    Source.__table__.create(db.connection())
    Section.__table__.create(db.connection())
    start = perf_counter()
    ingest(db, json.loads(CATALOG.read_text()))
    db.flush()
    ingestion = 1000 * (perf_counter() - start)
    rank1 = rank3 = 0
    times = []
    misses = []
    for query, truth in LABELS:
        start = perf_counter()
        rows = retrieve(db, query, top_k=3)
        times.append((perf_counter() - start) * 1000)
        hits = [source.id for _, source in rows]
        rank1 += int(bool(hits) and hits[0] == truth)
        rank3 += int(truth in hits)
        if not hits or hits[0] != truth:
            misses.append(query)
    db.rollback()
print(
    "Retrieval:",
    len(LABELS),
    "labelled queries, correct first:",
    rank1,
    "found in first three:",
    rank3,
    "first misses:",
    misses,
    "median ms:",
    round(st.median(times), 2),
    "fresh ingest ms:",
    round(ingestion, 2),
)
r = os.getenv("ARAN_OCR_ROOT")
if r:
    os.environ.update(
        PATH=r + "/usr/bin:" + os.environ["PATH"],
        LD_LIBRARY_PATH=r + "/usr/lib/x86_64-linux-gnu",
        TESSDATA_PREFIX=r + "/usr/share/tesseract-ocr/5/tessdata",
    )
words = matched = tp = fp = fn = 0
durations = []
for label, font, expected in [
    (
        "INR 4500 UPI successful",
        "DejaVuSans.ttf",
        {"amount": "4500", "method": "UPI", "status": "successful"},
    ),
    (
        "PhonePe INR 760 pending",
        "DejaVuSans.ttf",
        {"platform": "PhonePe", "amount": "760", "status": "pending"},
    ),
    (
        "கட்டணம் 4500 ரூபாய்",
        "/usr/share/fonts/truetype/noto/NotoSansTamil-Regular.ttf",
        {"amount": "4500"},
    ),
    (
        "பணம் செலுத்தப்பட்டது",
        "/usr/share/fonts/truetype/noto/NotoSansTamil-Regular.ttf",
        {},
    ),
]:
    im = Image.new("RGB", (750, 130), "white")
    ImageDraw.Draw(im).text(
        (12, 12), label, fill="black", font=ImageFont.truetype(font, 34)
    )
    actual, _ = ocr(im)
    # Exact word positions, Unicode join controls ignored; only synthetic labels.
    observed = actual.replace("\u200c", "").replace("\u200d", "").split()
    words += max(len(label.split()), len(observed))
    matched += sum(a == b for a, b in zip(label.split(), observed))
    buf = io.BytesIO()
    im.save(buf, "PNG")
    now = perf_counter()
    out = analyze("sample.png", "image/png", buf.getvalue())
    durations.append(1000 * (perf_counter() - now))
    predicted = {(f["key"], f["value"]) for f in out["fields"]}
    actual = set(expected.items())
    tp += len(actual & predicted)
    fp += len(predicted - actual)
    fn += len(actual - predicted)
print(
    "4 synthetic images: exact-position words",
    matched,
    "/",
    words,
    "fields TP/FP/FN",
    tp,
    fp,
    fn,
    "median end-to-end OCR ms",
    round(st.median(durations), 2),
)
api_url = os.getenv("ARAN_VERIFY_API", "http://127.0.0.1:38612")
assert urlsplit(api_url).hostname in {"127.0.0.1", "localhost"}
with httpx.Client(base_url=api_url + "/api/v1") as c:
    incident = c.post("/incidents", json={"source": "web"}).json()["id"]
    lat = []
    for query, _ in LABELS[:6]:
        now = perf_counter()
        c.post(
            f"/incidents/{incident}/messages",
            json={"content": query, "clientMessageId": uuid4().hex},
        ).raise_for_status()
        lat.append((perf_counter() - now) * 1000)
    c.delete(f"/incidents/{incident}").raise_for_status()
    print("Six live message requests median ms", round(st.median(lat), 2))
usage = resource.getrusage(resource.RUSAGE_CHILDREN)
print(
    "Benchmark child CPU seconds",
    round(usage.ru_utime + usage.ru_stime, 2),
    "peak child RSS KiB",
    usage.ru_maxrss,
)
