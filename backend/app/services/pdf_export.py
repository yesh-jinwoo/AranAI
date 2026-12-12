"""Phase 6.6 Professional A4 PDF Report Generation Service (WeasyPrint)."""

from datetime import UTC, datetime
import hashlib
import html
import io
import re
from app.knowledge.ingest import approved_url
from app.services.report_review import content_fingerprint
from uuid import UUID

from pypdf import PdfReader, PdfWriter
import weasyprint

from app.agent.privacy import sanitize
from app.schemas.consolidated import Money
from app.schemas.pdf_export import PdfDocumentResult
from app.schemas.report_draft import ReportDraft
from app.schemas.report_review import ApprovedReportSnapshot, ReportReviewResponse, XSS_OR_UNSAFE
from app.services.consolidation import PRIVATE

MAX_TOTAL_TEXT_CHARS = 50_000
MAX_TIMELINE_EVENTS = 200
MAX_EVIDENCE_ITEMS = 50
MAX_PDF_BYTES = 10 * 1024 * 1024

FINANCIAL_CATEGORIES = frozenset({"upi_fraud", "financial_fraud", "fake_website"})
EVID_LINK_RE = re.compile(r"\[(EVID-\d{3,})\]")


class PdfEligibilityError(Exception):
    status_code = 409


class PdfValidationError(Exception):
    status_code = 422


def _blocked_url_fetcher(url: str, timeout: int = 10, ssl_context=None):
    """Block all external network and arbitrary filesystem fetches during PDF rendering."""
    raise ValueError("Resource fetching is disabled during PDF rendering.")


def safe_pdf_filename(reference: str | None, approved_at: datetime, report_id: UUID) -> str:
    """Return a deterministic, header- and path-safe PDF filename."""
    date_part = approved_at.astimezone(UTC).strftime("%Y%m%d")
    short_id = report_id.hex[:4].upper()
    return f"ARAN_AI_Incident_Report_{date_part}_{short_id}.pdf"


def _validate_official_url(url: str) -> str | None:
    if not isinstance(url, str) or not url.strip():
        return None
    if any(c.isspace() or ord(c) < 32 for c in url):
        return None
    try:
        return url if approved_url(url) else None
    except ValueError:
        return None


def _esc(val: object) -> str:
    if val is None:
        return "—"
    return html.escape(str(val), quote=True)


def _linkify_evid(text: str, valid_codes: set[str]) -> str:
    escaped = _esc(text)
    if not valid_codes:
        return escaped

    def _repl(match: re.Match[str]) -> str:
        code = match.group(1)
        if code in valid_codes:
            anchor = code.lower()
            return f'<a class="evid-ref" href="#{anchor}">[{code}]</a>'
        return match.group(0)

    return EVID_LINK_RE.sub(_repl, escaped)


def _revalidate_approved_content(draft: ReportDraft) -> None:
    texts_to_check = [
        draft.title,
        draft.executiveSummary,
        draft.detailedNarrative,
        draft.structuredDetails.description or "",
        draft.structuredDetails.platform or "",
        draft.structuredDetails.timeline or "",
        *draft.actionsTaken,
        *draft.missingAndConflicts.uncertaintyNotes,
    ]
    total_chars = sum(len(t) for t in texts_to_check)
    if total_chars > MAX_TOTAL_TEXT_CHARS:
        raise PdfValidationError("Approved report text exceeds maximum PDF resource limit.")

    if draft.timeline:
        tl_count = (
            len(draft.timeline.events)
            + len(draft.timeline.undatedEvents)
            + len(draft.timeline.uncertainOrderEvents)
        )
        if tl_count > MAX_TIMELINE_EVENTS:
            raise PdfValidationError("Timeline event count exceeds maximum PDF resource limit.")

    if draft.evidenceSummary and len(draft.evidenceSummary.inventory) > MAX_EVIDENCE_ITEMS:
        raise PdfValidationError("Evidence item count exceeds maximum PDF resource limit.")

    for text in texts_to_check:
        if not text:
            continue
        if sanitize(text)[1] or PRIVATE.search(text):
            raise PdfValidationError("Prohibited sensitive information detected in approved report content.")
        if XSS_OR_UNSAFE.search(text):
            raise PdfValidationError("Unsafe markup detected in approved report content.")


def _should_include_financial(draft: ReportDraft) -> bool:
    fin = draft.financialInformation
    if fin.reportedLoss is not None or fin.confirmedTransactionAmounts or fin.hasAmountConflict:
        return True
    cat = draft.classification.categoryCode or draft.classification.suggestedCode
    return cat in FINANCIAL_CATEGORIES


def _build_html(
    snapshot: ApprovedReportSnapshot,
    *,
    incident_reference: str,
) -> str:
    draft = snapshot.content
    valid_evids = (
        {item.referenceCode for item in draft.evidenceSummary.inventory}
        if draft.evidenceSummary
        else set()
    )
    footer_ref = _esc(incident_reference or str(snapshot.incidentId)[:8])
    approved_str = snapshot.approvedAt.astimezone(UTC).strftime("%Y-%m-%d %H:%M UTC")
    generated_str = draft.metadata.generatedAt.astimezone(UTC).strftime("%Y-%m-%d %H:%M UTC")

    # Section 1: Classification
    cls = draft.classification
    cat_display = cls.categoryLabel or cls.suggestedLabel or "Unclassified"

    # Section 4: Structured Details
    sd = draft.structuredDetails
    detail_rows = [
        ("Occurred Date", sd.occurredAt or "Unspecified"),
        ("Date Precision", sd.occurredAtPrecision or "unspecified"),
        ("Approximate Time", sd.timeApprox or "Unspecified"),
        ("Platform / Service", sd.platform or "Unspecified"),
        ("Transaction Authorized", "Yes" if sd.transactionAuthorized is True else "No" if sd.transactionAuthorized is False else "Unspecified"),
        ("Account Accessible", "Yes" if sd.accountAccessible is True else "No" if sd.accountAccessible is False else "Unspecified"),
        ("Complaint Submitted", "Yes" if sd.complaintSubmitted is True else "No" if sd.complaintSubmitted is False else "Unspecified"),
    ]
    detail_html = "".join(
        f"<tr><th>{_esc(k)}</th><td>{_esc(v)}</td></tr>" for k, v in detail_rows
    )

    # Section 5: Financial Information (optional)
    financial_html = ""
    if _should_include_financial(draft):
        fin = draft.financialInformation
        loss_str = f"{fin.reportedLoss.currency} {fin.reportedLoss.amount}" if fin.reportedLoss else "Not reported"
        tx_rows = (
            "".join(
                f"<li>{_esc(tx.amount.currency)} {_esc(tx.amount.amount)} (evidence {_esc(str(tx.evidenceId)[:8])})</li>"
                for tx in fin.confirmedTransactionAmounts
            )
            or "<li>None confirmed</li>"
        )
        conflict_banner = (
            f'<p class="notice"><strong>Discrepancy:</strong> {_esc(fin.conflictNote)}</p>'
            if fin.hasAmountConflict and fin.conflictNote
            else ""
        )
        financial_html = f"""
        <section>
          <h2>5. Financial Information</h2>
          <table class="kv">
            <tr><th>Reported Loss</th><td>{_esc(loss_str)}</td></tr>
            <tr><th>Confirmed Transaction Amounts</th><td><ul>{tx_rows}</ul></td></tr>
          </table>
          {conflict_banner}
        </section>
        """

    # Section 6: Incident Timeline
    if draft.timeline and (draft.timeline.events or draft.timeline.undatedEvents or draft.timeline.uncertainOrderEvents):
        ev_items = []
        for ev in draft.timeline.events:
            when = f"{ev.occurredDate or 'Unknown date'}" + (f" {ev.occurredTime}" if ev.occurredTime else "")
            refs_html = " ".join(
                f'<a class="evid-ref" href="#{_esc(r.lower())}">[{_esc(r)}]</a>'
                for r in ev.evidenceReferences
                if r in valid_evids
            )
            ev_items.append(
                f"<tr><td>{_esc(when)}</td><td>{_esc(ev.title)}<br/><span class='muted'>{_esc(ev.description)}</span> {refs_html}</td><td>{_esc(ev.confirmationStatus)}</td></tr>"
            )
        undated_html = ""
        if draft.timeline.undatedEvents:
            u_lis = "".join(f"<li>{_esc(u.title)}: {_esc(u.description)}</li>" for u in draft.timeline.undatedEvents)
            undated_html = f"<h3>Undated Events</h3><ul>{u_lis}</ul>"
        timeline_html = f"""
        <section>
          <h2>6. Incident Timeline</h2>
          <table class="grid">
            <thead><tr><th>When</th><th>Event</th><th>Status</th></tr></thead>
            <tbody>{"".join(ev_items) or "<tr><td colspan='3'>No dated events recorded.</td></tr>"}</tbody>
          </table>
          {undated_html}
        </section>
        """
    else:
        timeline_html = "<section><h2>6. Incident Timeline</h2><p class='muted'>No timeline events recorded.</p></section>"

    # Section 7: Evidence Summary
    if draft.evidenceSummary and draft.evidenceSummary.inventory:
        ev_rows = []
        for item in draft.evidenceSummary.inventory:
            anchor = item.referenceCode.lower()
            fields_str = ", ".join(
                f"{rv.key}={f'{rv.value.currency} {rv.value.amount}' if isinstance(rv.value, Money) else rv.value}"
                for rv in item.confirmedFields
            ) or "None confirmed"
            sha_disp = item.integrity.sha256 or "Unavailable"
            ev_rows.append(
                f"""<tr id="{_esc(anchor)}">
                  <td><strong>{_esc(item.referenceCode)}</strong></td>
                  <td>{_esc(item.displayName)}<br/><span class="muted">{_esc(item.category)} · {_esc(item.mimeType)}</span></td>
                  <td>{_esc(item.lifecycleState)} ({_esc(item.pendingCount)} pending)<br/><span class="muted">{_esc(fields_str)}</span></td>
                  <td><code>{_esc(sha_disp)}</code></td>
                </tr>"""
            )
        evidence_html = f"""
        <section>
          <h2>7. Evidence Summary</h2>
          <table class="grid">
            <thead><tr><th>Ref</th><th>Attachment</th><th>Confirmation &amp; Fields</th><th>SHA-256</th></tr></thead>
            <tbody>{"".join(ev_rows)}</tbody>
          </table>
          <p class="muted">{_esc(draft.evidenceSummary.limitationsStatement)}</p>
        </section>
        """
    else:
        evidence_html = "<section><h2>7. Evidence Summary</h2><p class='muted'>No evidence attachments uploaded.</p></section>"

    # Section 8: Actions Already Taken
    actions_lis = "".join(f"<li>{_esc(a)}</li>" for a in draft.actionsTaken) or "<li class='muted'>None reported.</li>"

    # Section 9: Recommended Next Actions
    rec_lis = "".join(
        f"<li><strong>[{_esc(r.priority.upper())}]</strong> {_esc(r.action)}</li>"
        for r in draft.recommendedNextActions
    ) or "<li class='muted'>None.</li>"

    # Section 10: Official References
    ref_lis = []
    seen_sources = set()
    for ref in draft.officialReferences:
        safe_url = _validate_official_url(ref.url)
        if safe_url and safe_url not in seen_sources:
            seen_sources.add(safe_url)
            ref_lis.append(
                f'<li>{_esc(ref.publisher)} — {_esc(ref.title)} (<a href="{_esc(safe_url)}">{_esc(safe_url)}</a>, verified {_esc(ref.verified)})</li>'
            )
    refs_html = "".join(ref_lis) or "<li class='muted'>No official references attached.</li>"

    # Section 11: Missing Info & Discrepancies
    mc = draft.missingAndConflicts
    missing_items = []
    if mc.essentialMissing:
        missing_items.append(f"<li><strong>Missing essential details:</strong> {_esc(', '.join(mc.essentialMissing))}</li>")
    for c in mc.conflicts:
        missing_items.append(f"<li><strong>Conflict ({_esc(c.field)}):</strong> {_esc(c.reason)}</li>")
    for note in mc.uncertaintyNotes:
        missing_items.append(f"<li>{_esc(note)}</li>")
    missing_html = "".join(missing_items) or "<li class='muted'>No open discrepancies or missing items recorded.</li>"

    narrative_paragraphs = "".join(
        f"<p>{_linkify_evid(line, valid_evids)}</p>"
        for line in draft.detailedNarrative.splitlines()
        if line.strip()
    )

    return f"""<!DOCTYPE html>
<html lang="{_esc(snapshot.language)}">
<head>
<meta charset="utf-8" />
<title>ARAN AI Cybercrime Incident Report</title>
<style>
  @page {{
    size: A4 portrait;
    margin: 18mm 16mm 20mm 16mm;
    @bottom-left {{
      content: "ARAN AI · Local Ref: {footer_ref} · AI-assisted report";
      font-family: "Noto Sans", "Noto Sans Tamil", "DejaVu Sans", sans-serif;
      font-size: 8pt;
      color: #555555;
    }}
    @bottom-right {{
      content: "Page " counter(page) " of " counter(pages);
      font-family: "Noto Sans", "Noto Sans Tamil", "DejaVu Sans", sans-serif;
      font-size: 8pt;
      color: #555555;
    }}
  }}
  body {{
    font-family: "Noto Sans", "Noto Sans Tamil", "DejaVu Sans", sans-serif;
    font-size: 10pt;
    line-height: 1.45;
    color: #111111;
  }}
  header {{
    border-bottom: 2px solid #222222;
    padding-bottom: 8px;
    margin-bottom: 14px;
  }}
  header h1 {{
    font-size: 15pt;
    margin: 0 0 4px 0;
  }}
  .meta-bar {{
    font-size: 8.5pt;
    color: #444444;
  }}
  h2 {{
    font-size: 11.5pt;
    border-bottom: 1px solid #cccccc;
    padding-bottom: 3px;
    margin-top: 14px;
    margin-bottom: 6px;
    page-break-after: avoid;
  }}
  h3 {{
    font-size: 10pt;
    margin: 8px 0 4px 0;
    page-break-after: avoid;
  }}
  table {{
    width: 100%;
    border-collapse: collapse;
    margin-bottom: 8px;
    font-size: 9pt;
  }}
  thead {{
    display: table-header-group;
  }}
  tr {{
    break-inside: avoid;
    page-break-inside: avoid;
  }}
  th, td {{
    border: 1px solid #d4d4d4;
    padding: 5px 7px;
    text-align: left;
    vertical-align: top;
  }}
  th {{
    background-color: #f3f4f6;
    font-weight: 600;
  }}
  table.kv th {{
    width: 32%;
  }}
  .muted {{
    color: #555555;
    font-size: 8.8pt;
  }}
  .notice {{
    border: 1px solid #999999;
    background-color: #f8f9fa;
    padding: 6px 8px;
    font-size: 9pt;
  }}
  .evid-ref {{
    color: #111111;
    font-weight: 600;
    text-decoration: underline;
  }}
  ul {{
    margin: 4px 0 8px 18px;
    padding: 0;
  }}
  li {{
    margin-bottom: 3px;
  }}
  code {{
    font-size: 7.5pt;
    word-break: break-all;
    overflow-wrap: anywhere;
  }}
</style>
</head>
<body>
  <header>
    <h1>{_esc(draft.title)}</h1>
    <p class="muted">ARAN AI — AI-Assisted Cybercrime Incident Report</p>
    <div class="meta-bar">
      <strong>Local Reference:</strong> {footer_ref} &nbsp;|&nbsp;
      <strong>Approved Revision:</strong> {_esc(snapshot.reportRevision)} &nbsp;|&nbsp;
      <strong>Language:</strong> {_esc(snapshot.language)} &nbsp;|&nbsp;
      <strong>Prepared:</strong> {_esc(generated_str)} &nbsp;|&nbsp;
      <strong>Approved:</strong> {_esc(approved_str)}
    </div>
  </header>

  <section>
    <h2>1. Classification</h2>
    <table class="kv">
      <tr><th>Category</th><td>{_esc(cat_display)}</td></tr>
      <tr><th>Confirmation Status</th><td>{_esc(cls.confirmationStatus)}</td></tr>
      <tr><th>Classification Note</th><td>{_esc(cls.uncertaintyWording)}</td></tr>
    </table>
  </section>

  <section>
    <h2>2. Executive Summary</h2>
    <p>{_linkify_evid(draft.executiveSummary, valid_evids)}</p>
  </section>

  <section>
    <h2>3. Detailed Narrative</h2>
    {narrative_paragraphs}
  </section>

  <section>
    <h2>4. Structured Incident Details</h2>
    <table class="kv">
      {detail_html}
    </table>
  </section>

  {financial_html}
  {timeline_html}
  {evidence_html}

  <section>
    <h2>8. Actions Already Taken</h2>
    <ul>{actions_lis}</ul>
  </section>

  <section>
    <h2>9. Recommended Next Actions</h2>
    <ul>{rec_lis}</ul>
  </section>

  <section>
    <h2>10. Official References</h2>
    <ul>{refs_html}</ul>
  </section>

  <section>
    <h2>11. Missing Information &amp; Discrepancies</h2>
    <ul>{missing_html}</ul>
  </section>

  <section style="break-inside: avoid">
    <h2>12. User Review, Approval &amp; Disclaimer</h2>
    <p class="notice">{_esc(draft.disclaimer)}</p>
    <table class="kv">
      <tr><th>Approval Status</th><td>Approved by user on {_esc(approved_str)}</td></tr>
      <tr><th>Content Integrity Fingerprint (SHA-256)</th><td><code>{_esc(snapshot.contentFingerprint)}</code><br/><span class="muted">{_esc(snapshot.fingerprintNote)}</span></td></tr>
    </table>
  </section>
</body>
</html>"""


def _sanitize_pdf_metadata(raw_pdf: bytes) -> tuple[bytes, int]:
    reader = PdfReader(io.BytesIO(raw_pdf))
    page_count = len(reader.pages)
    if page_count < 1:
        raise PdfValidationError("Generated PDF has zero pages.")
    writer = PdfWriter()
    writer.append(reader)
    writer.add_metadata(
        {
            "/Title": "ARAN AI Cybercrime Incident Report",
            "/Author": "ARAN AI",
            "/Subject": "AI-assisted incident report",
            "/Producer": "ARAN AI",
            "/Creator": "ARAN AI",
        }
    )
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue(), page_count


def render_approved_report_pdf(
    review: ReportReviewResponse,
    *,
    incident_reference: str = "",
    at: datetime | None = None,
) -> PdfDocumentResult:
    """Render an approved, non-stale ReportReviewResponse to an in-memory A4 PDF."""
    if review.lifecycleState != "approved" or review.approvedSnapshot is None:
        raise PdfEligibilityError("Only an approved report can be exported to PDF.")
    if review.stale:
        raise PdfEligibilityError("Cannot export a stale report; regenerate and re-approve first.")

    snapshot = review.approvedSnapshot
    _revalidate_approved_content(snapshot.content)

    if content_fingerprint(snapshot.content.model_dump(mode="json")) != snapshot.contentFingerprint:
        raise PdfValidationError("The approved content fingerprint does not match.")

    local_ref = review.reportReference or incident_reference
    html_doc = _build_html(snapshot, incident_reference=local_ref)
    raw_pdf = weasyprint.HTML(
        string=html_doc,
        url_fetcher=_blocked_url_fetcher,
    ).write_pdf()

    if not raw_pdf.startswith(b"%PDF-"):
        raise PdfValidationError("Generated output is not a valid PDF.")

    final_pdf, page_count = _sanitize_pdf_metadata(raw_pdf)
    if len(final_pdf) > MAX_PDF_BYTES:
        raise PdfValidationError("Generated PDF exceeds maximum allowed size.")

    now = at or datetime.now(UTC)
    filename = safe_pdf_filename(incident_reference, snapshot.approvedAt, review.reportId)
    digest = hashlib.sha256(final_pdf).hexdigest()

    return PdfDocumentResult(
        content=final_pdf,
        filename=filename,
        sha256=digest,
        page_count=page_count,
        size_bytes=len(final_pdf),
        generated_at=now,
    )
