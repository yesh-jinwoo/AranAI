"""Restricted subprocess. stdout contains only typed, unconfirmed proposals."""

import csv
import io
import json
import os
import subprocess
import sys
from pathlib import Path
from PIL import Image, ImageOps
import pypdfium2 as pdfium
from pypdf import PdfReader
from app.documents.fields import proposals
from app.documents.sandbox import confine

MAX_PIXELS = 8_000_000
MAX_PAGES = 6


def ocr(image):
    stream = io.BytesIO()
    ImageOps.grayscale(ImageOps.exif_transpose(image)).save(stream, format="PNG")
    result = subprocess.run(
        ["tesseract", "stdin", "stdout", "-l", "eng+tam", "--psm", "6", "tsv"],
        input=stream.getvalue(),
        capture_output=True,
        check=True,
        timeout=10,
    )
    rows = [
        r
        for r in csv.DictReader(result.stdout.decode().splitlines(), delimiter="\t")
        if r.get("text", "").strip()
    ]
    scores = [float(r["conf"]) for r in rows if float(r["conf"]) >= 0]
    return " ".join(r["text"] for r in rows), round(
        sum(scores) / len(scores), 1
    ) if scores else None


def extract(kind):
    data = Path("input").read_bytes()
    if kind == "txt":
        text = data.decode("utf-8-sig")
        if len(text) > 48000 or any(ord(c) < 32 and c not in "\n\r\t" for c in text):
            raise ValueError()
        yield text, 1, "text", None
    elif kind in ("png", "jpg", "jpeg"):
        with Image.open(io.BytesIO(data)) as im:
            if (
                im.format != ("PNG" if kind == "png" else "JPEG")
                or im.width * im.height > MAX_PIXELS
                or max(im.size) > 6000
                or getattr(im, "n_frames", 1) != 1
            ):
                raise ValueError()
            im.verify()
        with Image.open(io.BytesIO(data)) as im:
            text, score = ocr(im)
            yield text, 1, "ocr", score
    elif kind == "pdf":
        if not data.startswith(b"%PDF-"):
            raise ValueError()
        reader = PdfReader(io.BytesIO(data), strict=True)
        if reader.is_encrypted:
            raise PermissionError()
        if not 1 <= len(reader.pages) <= MAX_PAGES:
            raise ValueError()
        with pdfium.PdfDocument(data) as doc:
            for i, page in enumerate(reader.pages):
                text = page.extract_text() or ""
                if len(text.strip()) >= 8:
                    yield text, i + 1, "pdf-text", None
                else:
                    rendered = doc[i]
                    try:
                        w, h = rendered.get_size()
                        if min(w, h) <= 0 or max(w, h) > 5000 or w * h * 4 > MAX_PIXELS:
                            raise ValueError()
                        bitmap = rendered.render(scale=2)
                        text, score = ocr(bitmap.to_pil())
                        bitmap.close()
                    finally:
                        rendered.close()
                    yield text, i + 1, "ocr", score
    else:
        raise ValueError()


def main():
    confine()
    fields, methods = [], []
    redacted = readable = False
    for text, page, method, score in extract(sys.argv[1]):
        if len(text) > 64000:
            raise ValueError()
        readable |= bool(text.strip())
        batch, changed = proposals(text, page, method, score)
        redacted |= changed
        fields.extend(batch)
        methods.append(method)
    print(
        json.dumps(
            dict(
                fields=fields[:40],
                methods=methods,
                redacted=redacted,
                readable=readable,
            )
        )
    )


if __name__ == "__main__":
    try:
        main()
    except PermissionError:
        sys.exit(3)
    except (FileNotFoundError, subprocess.CalledProcessError, RuntimeError):
        sys.exit(4)
    except Exception:
        sys.exit(2)
