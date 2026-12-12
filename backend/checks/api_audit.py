"""Compare exercised method/path pairs to live OpenAPI, using a fresh synthetic incident."""
import os
from urllib.parse import urlsplit
from uuid import uuid4
import httpx

url = os.environ["ARAN_VERIFY_API"]
assert urlsplit(url).hostname in {"localhost", "127.0.0.1"}
with httpx.Client(base_url=url, timeout=130) as client:
    routes = client.get("/openapi.json").json()["paths"]
    expected = {(m.upper(),p) for p,d in routes.items() for m in d}
    covered = set()
    ids = {}
    def call(method, path, status=200, **kwargs):
        pattern = "/api/v1" + path
        res = client.request(method,pattern.format(**ids),**kwargs)
        assert res.status_code == status, (method,pattern,status,res.status_code)
        covered.add((method,pattern))
        return res.json() if res.content and "json" in res.headers["content-type"] else None

    call("GET","/health")
    inc = "/incidents/{incident_id}"
    ids["incident_id"] = call("POST","/incidents",201,json={})["id"]
    call("GET","/incidents")
    call("POST",inc+"/messages",json={"content":"A synthetic seller kept my advance on PhonePe.","clientMessageId":uuid4().hex})
    call("GET",inc+"/messages")
    call("POST",inc+"/classification/confirm",json={"category":"fake_website","confirmedByUser":True})
    call("PATCH",inc,json={"financialLoss":{"amount":1200,"currency":"INR"}})
    for suffix in ("","/progress","/consolidated","/timeline","/evidence-summary"):
        call("GET",inc+suffix)
    assert call("POST",inc+"/guidance",json={"query":"Which documents should I prepare?"})["steps"]
    ev = call("POST",inc+"/evidence",201,files={"file":("sample.txt",b"INR 1200 UPI","text/plain")})["evidence"]
    ids["evidence_id"]=ev["id"]
    evidence = inc+"/evidence/{evidence_id}"
    call("GET",evidence)
    call("PATCH",evidence,json={"revision":0,"index":0,"value":ev["fields"][0]["value"]})
    worksheet = inc+"/report"
    legacy = call("POST",worksheet,json={"acknowledgeDisclaimer":True})
    call("GET",worksheet)
    legacy = call("PATCH",worksheet,json={"revision":legacy["revision"],"changes":{"description":"Synthetic shopping incident"}})
    call("POST",worksheet+"/confirm",json={"revision":legacy["revision"],"confirmed":True})
    call("POST",inc+"/reports/draft",json={})
    review = call("POST",inc+"/reports/review",json={})
    ids["report_id"] = review["reportId"]
    item = inc+"/reports/{report_id}"
    call("DELETE",worksheet,204)
    call("GET",item)
    call("POST",item+"/validate")
    review=call("POST",item+"/regenerate",json={"expectedReportRevision":review["reportRevision"]})
    def versions():
        return dict(expectedReportRevision=review["reportRevision"],expectedIncidentRevision=review["sourceIncidentRevision"])
    review=call("PATCH",item,json={**versions(),"narrative":{"title":"Synthetic audit report"}})
    call("POST",item+"/approve",json={**versions(),"acknowledgeReview":True,"acknowledgeConflicts":True})
    call("GET",item+"/pdf")
    call("DELETE",evidence,204)
    call("DELETE",inc+"/messages")
    call("DELETE",inc,204)
    assert covered == expected, expected-covered
    print(f"{len(covered)} distinct OpenAPI operations passed")
