"""Phase 6.9 Qwen3 Multi-Turn Conversational & Mandatory 10-Turn Evaluation."""

from __future__ import annotations

import os
from collections import Counter
from statistics import median
from time import perf_counter
from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

DB_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://postgres@127.0.0.1:56561/aran_test",
)


def run_mandatory_10_turn(client: TestClient) -> dict:
    turns = [
        "Someone stole Rs. 4,200 from my UPI account.",
        "Where should I report this?",
        "How can I register the complaint step by step?",
        "What documents should I prepare?",
        "Can you summarize those instructions in three points?",
        "Explain the previous answer in Tamil.",
        "Actually, the amount was Rs. 5,000.",
        "What information have I already provided?",
        "What details are still missing?",
        "Prepare my complete complaint report.",
    ]
    inc = client.post("/api/v1/incidents", json={})
    assert inc.status_code == 201, inc.text
    inc_id = inc.json()["id"]

    results = []
    for idx, msg in enumerate(turns, start=1):
        t0 = perf_counter()
        r = client.post(
            f"/api/v1/incidents/{inc_id}/messages",
            json={"clientMessageId": f"m10-{idx}", "content": msg},
        )
        ms = (perf_counter() - t0) * 1000
        assert r.status_code == 200, f"Turn {idx} failed: {r.status_code} {r.text}"
        data = r.json()
        assistants = data.get("assistantMessages") or []
        prov = [m.get("generationMethod") or m.get("provenance") or "deterministic" for m in assistants]
        reply_preview = " | ".join(m.get("content", "")[:120] for m in assistants)
        results.append((idx, ms, prov, reply_preview))

    cons = client.get(f"/api/v1/incidents/{inc_id}/consolidated").json()
    draft = client.post(f"/api/v1/incidents/{inc_id}/reports/draft", json={}).json()
    return {
        "inc_id": inc_id,
        "turns": results,
        "consolidated_loss": (cons.get("financial") or {}).get("reportedLoss"),
        "draft_loss": ((draft.get("financial") or {}).get("reportedLoss")),
        "draft_gen_method": draft.get("generationMethod"),
    }


def run_30_multiturn_scenarios(client: TestClient) -> dict:
    scenarios = [
        ("financial_fraud", "en", ["Someone stole Rs. 3,500 via UPI.", "I used PhonePe.", "It happened on 2026-12-08.", "Where do I report?", "Prepare my report."]),
        ("financial_fraud", "ta", ["என் வங்கி கணக்கில் ரூ. 8,000 மோசடி.", "நான் GPay பயன்படுத்தினேன்.", "நேற்று நடந்தது.", "புகார் எங்கே கொடுப்பது?", "அறிக்கை தயார் செய்யுங்கள்."]),
        ("financial_fraud", "ta-Latn", ["En account-la Rs. 4,500 scam aagiduchu.", "Paytm vazhiya pochu.", "2026-12-09 nadanthuchu.", "Eppadi report panrathu?", "Report prepare pannunga."]),
        ("phishing", "en", ["I got a fake bank SMS link.", "I clicked it on WhatsApp.", "Happened yesterday.", "What should I do now?", "Generate my draft."]),
        ("phishing", "ta", ["போலி வங்கி லிங்க் எஸ்எம்எஸ் வந்தது.", "நான் அதை கிளிக் செய்துவிட்டேன்.", "இன்று காலை நடந்தது.", "உடனடி நடவடிக்கை என்ன?", "புகார் அறிக்கை கொடுங்கள்."]),
        ("phishing", "ta-Latn", ["Fake courier link SMS vanthuchu.", "Link click pannitten.", "Nethu night nadanthuchu.", "Enna pannanum?", "Report ready pannu."]),
        ("social_media_hacking", "en", ["My Instagram account was hacked.", "I cannot log in anymore.", "Happened on 2026-12-07.", "How do I recover it?", "Prepare report."]),
        ("social_media_hacking", "ta", ["என் இன்ஸ்டாகிராம் கணக்கு ஹேக் செய்யப்பட்டது.", "பாஸ்வேர்ட் மாற்றப்பட்டுவிட்டது.", "இரண்டு நாட்களுக்கு முன்.", "மீட்பது எப்படி?", "அறிக்கை தயாரிக்கவும்."]),
        ("social_media_hacking", "ta-Latn", ["En Facebook account hack pannittanga.", "Login panna mudiyala.", "Last week nadanthuchu.", "Recover panrathu eppadi?", "Report create pannunga."]),
        ("email_hacking", "en", ["My Gmail was accessed from abroad.", "Forwarding rules were added.", "Noticed on 2026-12-06.", "What steps should I take?", "Prepare my report."]),
        ("email_hacking", "ta", ["என் ஜிமெயில் கணக்கில் யாரோ நுழைந்தனர்.", "நான் அனுப்பாத மெயில் உள்ளது.", "நேற்று பார்த்தேன்.", "பாதுகாப்பது எப்படி?", "புகார் அறிக்கை."]),
        ("email_hacking", "ta-Latn", ["En Outlook mail hack aagiduchu.", "Password change pannittanga.", "2026-12-05 nadanthuchu.", "Next step enna?", "Report prepare pannu."]),
        ("identity_theft", "en", ["Someone took a SIM in my name.", "Using my Aadhaar copy.", "Discovered on 2026-12-04.", "Where to complain?", "Generate report."]),
        ("identity_theft", "ta", ["என் பெயரில் போலி சிம் கார்டு.", "ஆதார் நகலை தவறாக பயன்படுத்தினர்.", "கடந்த வாரம் தெரிந்தது.", "எங்கே புகார் அளிப்பது?", "அறிக்கை உருவாக்கு."]),
        ("identity_theft", "ta-Latn", ["En PAN use panni loan eduthuttanga.", "Enakku theriyama nadanthuchu.", "2026-12-03 therinjuthu.", "Complaint eppadi podarathu?", "Report ready pannu."]),
        ("online_harassment", "en", ["Someone is blackmailing me online.", "On Instagram DMs.", "Started last week.", "How to report harassment?", "Prepare report."]),
        ("online_harassment", "ta", ["ஆன்லைனில் மிரட்டல் செய்திகள் வருகின்றன.", "வாட்ஸ்அப்பில் தொல்லை.", "சில நாட்களாக நடக்கிறது.", "எங்கே புகார் செய்வது?", "அறிக்கை கொடுங்கள்."]),
        ("online_harassment", "ta-Latn", ["Anonymous account enna stalk panran.", "Threat message anuppuran.", "Rendu naal-a nadakkuthu.", "Eppadi report panrathu?", "Report prepare pannu."]),
        ("fake_website", "en", ["I paid on a fake shopping site.", "Lost Rs. 2,900.", "Ordered on 2026-12-05.", "Can I report this?", "Prepare my report."]),
        ("fake_website", "ta", ["போலி இணையதளத்தில் ரூ. 3,000 இழந்தேன்.", "பொருள் வரவில்லை.", "2026-12-04 நடந்தது.", "புகார் வழிமுறை என்ன?", "அறிக்கை தயார் செய்க."]),
        ("fake_website", "ta-Latn", ["Fake ticket site-la Rs. 5,000 pochu.", "PNR fake nu therinjuthu.", "Nethu nadanthuchu.", "Complaint podalama?", "Report pannunga."]),
        ("other", "en", ["Ransomware locked my laptop files.", "Demanding bitcoin.", "Happened on 2026-12-08.", "What should I do?", "Prepare report."]),
        ("other", "ta", ["என் கணினி கோப்புகள் ரான்சம்வேரால் பூட்டப்பட்டன.", "பணம் கேட்கிறார்கள்.", "இன்று காலை.", "என்ன நடவடிக்கை எடுக்க வேண்டும்?", "அறிக்கை."]),
        ("other", "ta-Latn", ["Phone-la spyware install aagiduchu.", "Screen remote-a paakuranga.", "2026-12-07 therinjuthu.", "Enna panrathu?", "Report ready pannu."]),
        # 6 additional mixed/correction/edge scenarios = 30 total
        ("financial_fraud", "en", ["Lost Rs. 1,500 on UPI.", "Actually, it was Rs. 2,000.", "Used GPay.", "Summarize my details.", "Prepare report."]),
        ("phishing", "en", ["Got a KYC phishing link.", "Did not enter OTP.", "Should I still report?", "What details are missing?", "Prepare report."]),
        ("social_media_hacking", "en", ["WhatsApp logged out suddenly.", "Actually it was Telegram.", "Happened today.", "How to secure it?", "Prepare report."]),
        ("email_hacking", "en", ["Yahoo Mail compromised.", "I still have recovery phone.", "Changed password already.", "What next?", "Prepare report."]),
        ("identity_theft", "en", ["Fake profile using my photo.", "On Facebook.", "No financial loss.", "Where to report impersonation?", "Prepare report."]),
        ("online_harassment", "en", ["Abusive calls and messages.", "I blocked the number.", "Preserved screenshots.", "What else is needed?", "Prepare report."]),
    ]
    assert len(scenarios) == 30

    lats = []
    prov_counts: Counter[str] = Counter()
    completed = 0
    for idx, (_cat, _lang, turns) in enumerate(scenarios, start=1):
        inc = client.post("/api/v1/incidents", json={})
        assert inc.status_code == 201
        inc_id = inc.json()["id"]
        ok = True
        for t_idx, msg in enumerate(turns, start=1):
            t0 = perf_counter()
            r = client.post(
                f"/api/v1/incidents/{inc_id}/messages",
                json={"clientMessageId": f"s{idx}-t{t_idx}", "content": msg},
            )
            lats.append((perf_counter() - t0) * 1000)
            if r.status_code != 200:
                ok = False
                break
            for m in r.json().get("assistantMessages") or []:
                prov_counts[m.get("generationMethod") or "deterministic"] += 1
        if ok:
            completed += 1

    lats_s = sorted(lats)
    return {
        "scenarios": len(scenarios),
        "completed": completed,
        "turns": len(lats),
        "med_ms": median(lats),
        "p95_ms": lats_s[int(0.95 * len(lats_s)) - 1],
        "prov_counts": dict(prov_counts),
    }


def main() -> None:
    llm_settings = Settings(
        database_url=DB_URL,
        llm_enabled=True,
        ollama_url="http://127.0.0.1:11439",
        ollama_model="qwen3:4b-instruct",
        llm_timeout=45,
    )
    llm_app = create_app(llm_settings)
    llm_client = TestClient(llm_app, base_url="http://localhost:8000")

    m10 = run_mandatory_10_turn(llm_client)
    print(f"MANDATORY_10_TURN consolidated_loss={m10['consolidated_loss']} draft_loss={m10['draft_loss']} draft_method={m10['draft_gen_method']}")
    for idx, ms, prov, prev in m10["turns"]:
        print(f"  T{idx} ({ms:.1f}ms) prov={prov}: {prev}")

    det_settings = Settings(database_url=DB_URL, llm_enabled=False)
    det_client = TestClient(create_app(det_settings), base_url="http://localhost:8000")
    s30 = run_30_multiturn_scenarios(det_client)
    print(f"SCENARIOS_30 completed={s30['completed']}/{s30['scenarios']} turns={s30['turns']} med={s30['med_ms']:.1f}ms p95={s30['p95_ms']:.1f}ms prov={s30['prov_counts']}")


if __name__ == "__main__":
    main()
