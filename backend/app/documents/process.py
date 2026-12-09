import json
import os
import signal
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import BoundedSemaphore
from fastapi import HTTPException

SLOTS = BoundedSemaphore(2)
TYPES = {
    "png": "image/png",
    "jpeg": "image/jpeg",
    "jpg": "image/jpeg",
    "pdf": "application/pdf",
    "txt": "text/plain",
}


def analyze(name, mime, data):
    ext = name.rsplit(".", 1)[-1].lower()
    if (
        "/" in name
        or "\\" in name
        or len(name) > 255
        or "." not in name
        or TYPES.get(ext) != mime
        or not data
    ):
        raise HTTPException(415)
    if ext == "txt" and data.startswith((b"%PDF-", b"MZ", b"PK\x03\x04", b"\x7fELF")):
        raise HTTPException(415)
    if not SLOTS.acquire(blocking=False):
        raise HTTPException(429)
    try:
        with TemporaryDirectory(prefix="aran-evidence-") as folder:
            Path(folder, "input").write_bytes(data)
            env = {
                "PATH": "/usr/local/bin:/usr/bin:/bin",
                "TMPDIR": folder,
                "HOME": folder,
                "OMP_THREAD_LIMIT": "1",
                "PYTHONDONTWRITEBYTECODE": "1",
                "PYTHONPATH": str(Path(__file__).resolve().parents[2]),
            }
            # Optional local unpacked distribution for non-root development.
            if root := os.getenv("ARAN_OCR_ROOT"):
                env.update(
                    ARAN_OCR_ROOT=root,
                    PATH=f"{root}/usr/bin:" + env["PATH"],
                    LD_LIBRARY_PATH=f"{root}/usr/lib/x86_64-linux-gnu",
                    TESSDATA_PREFIX=f"{root}/usr/share/tesseract-ocr/5/tessdata",
                )
            child = subprocess.Popen(
                [sys.executable, "-m", "app.documents.worker", ext],
                cwd=folder,
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            try:
                output, _ = child.communicate(timeout=18)
            except subprocess.TimeoutExpired:
                os.killpg(child.pid, signal.SIGKILL)
                child.communicate()
                raise HTTPException(408) from None
            if child.returncode:
                raise HTTPException({3: 422, 4: 503}.get(child.returncode, 415))
            return json.loads(output)
    finally:
        SLOTS.release()
