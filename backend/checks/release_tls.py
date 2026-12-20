"""Synthetic checks restricted to the release rehearsal on local TLS."""
import io
import os
import ssl
from pathlib import Path

import httpx
from PIL import Image, ImageDraw, ImageFont


def main():
    origin = "https://localhost:8443"
    tls = ssl.create_default_context(cafile=str(Path(os.environ["ARAN_QA_TLS"]) / "local.crt"))
    with httpx.Client(base_url=origin, headers={"Origin": origin}, verify=tls, trust_env=False,
                      timeout=25) as client:
        for route in ["/voice-worker.js", "/voice-assets/ort-wasm-simd-threaded.jsep.mjs"]:
            response = client.get(route)
            assert response.status_code == 200 and "javascript" in response.headers["content-type"]
        assert client.get("/api/v1/docs").status_code == 404
        body = client.post("/api/v1/incidents", json={"source": "web"})
        assert body.status_code == 201
        incident = "/api/v1/incidents/" + body.json()["id"]
        image = Image.new("RGB", (800, 100), "white")
        ImageDraw.Draw(image).text((15, 15), "INR 4500 UPI 2026-12-01", fill="black",
                                   font=ImageFont.truetype("DejaVuSans.ttf", 32))
        data = io.BytesIO()
        image.save(data, "PNG")
        evidence = incident + "/evidence"
        response = client.post(evidence, files={"file": ("receipt.png", data.getvalue(), "image/png")})
        assert response.status_code == 201, response.status_code
        receipt = response.json()["evidence"]
        index = next(i for i, f in enumerate(receipt["fields"])
                     if f["key"] == "amount" and f["method"] == "ocr" and f["value"] == "4500")
        assert not receipt["fields"][index]["confirmed"]
        decision = {"index": index, "value": "4200", "revision": receipt["revision"]}
        reviewed = client.patch(evidence + "/" + receipt["id"], json=decision)
        assert reviewed.status_code == 200
        amount = reviewed.json()["fields"][index]
        assert amount["confirmed"] and amount["value"] == "4200"
        report = incident + "/report"
        doc = client.post(report, json={"acknowledgeDisclaimer": True}).json()
        assert not doc["confirmed"] and client.get(report).json() == doc
        assert client.patch(incident, json={"platform": "Synthetic app"}).is_success
        assert client.post(report + "/confirm", json={
            "revision": doc["revision"], "confirmed": True}).status_code == 409
        print("PASS voice assets, OCR, correction, stored report and stale confirmation")


if __name__ == "__main__":
    main()
