from datetime import date

import pytest
from pydantic import ValidationError

from app.schemas.chat import ConfirmCategoryRequest, SendMessageRequest
from app.schemas.incidents import CategoryRef, CreateIncidentRequest, FinancialLoss, IncidentEditRequest, SuspectIdentifier
from app.schemas.reports import GenerateReportRequest


def test_valid_payloads():
    create_req = CreateIncidentRequest(source="web")
    assert create_req.source == "web"

    msg_req = SendMessageRequest(
        clientMessageId="msg_01-ABC",
        content="Someone asked for my OTP and took money via UPI.",
        pendingField="description",
    )
    assert msg_req.clientMessageId == "msg_01-ABC"

    edit_req = IncidentEditRequest(
        description="My password was hacked on Instagram yesterday.",
        occurredAt=date(2026, 11, 29),
        platform="Instagram",
        suspects=[SuspectIdentifier(type="account", value="@scammer_acc")],
        financialLoss=FinancialLoss(amount=5000.0, currency="INR", method="UPI"),
        actionsTaken=["Reported on cybercrime.gov.in"],
        category=CategoryRef(code="social_media_hacking", label="Social Media Hacking"),
    )
    assert edit_req.financialLoss is not None

    confirm_req = ConfirmCategoryRequest(category="upi_fraud", confirmedByUser=True)
    assert confirm_req.confirmedByUser is True

    report_req = GenerateReportRequest(acknowledgeDisclaimer=True)
    assert report_req.acknowledgeDisclaimer is True


@pytest.mark.parametrize(
    "bad_content",
    [
        "",
        "   ",
        "x" * 4001,
        "My OTP is 123456",
        "upi pin: 9988",
        "cvv 456",
        "My password is Secret123",
        "Card 4111 2222 3333 4444",
        "bank account 123456789012",
    ],
)
def test_send_message_rejects_empty_oversized_and_sensitive(bad_content):
    with pytest.raises(ValidationError):
        SendMessageRequest(clientMessageId="msg_1", content=bad_content, pendingField=None)


def test_send_message_rejects_missing_and_invalid_fields():
    with pytest.raises(ValidationError):
        SendMessageRequest(content="Hello")  # type: ignore[call-arg]

    with pytest.raises(ValidationError):
        SendMessageRequest(clientMessageId="bad id!", content="Valid text")

    with pytest.raises(ValidationError):
        SendMessageRequest(clientMessageId="msg_1", content="Valid text", pendingField="nonexistent_field")  # type: ignore[arg-type]


def test_incident_edit_requires_at_least_one_field_and_rejects_invalid_types():
    with pytest.raises(ValidationError):
        IncidentEditRequest()

    with pytest.raises(ValidationError):
        IncidentEditRequest(occurredAt="not-a-date")  # type: ignore[arg-type]

    with pytest.raises(ValidationError):
        IncidentEditRequest(financialLoss=FinancialLoss(amount=-10, currency="INR"))

    with pytest.raises(ValidationError):
        IncidentEditRequest(category=CategoryRef(code="invalid_code", label="Invalid"))  # type: ignore[arg-type]

    with pytest.raises(ValidationError):
        IncidentEditRequest(description="Valid", unexpectedField="nope")  # type: ignore[call-arg]


def test_confirm_category_rejects_false_confirmation_and_extra_fields():
    with pytest.raises(ValidationError):
        ConfirmCategoryRequest(category="upi_fraud", confirmedByUser=False)  # type: ignore[arg-type]

    with pytest.raises(ValidationError):
        ConfirmCategoryRequest(category="BAD-CODE", confirmedByUser=True)

    with pytest.raises(ValidationError):
        ConfirmCategoryRequest(category="upi_fraud", confirmedByUser=True, extra="bad")  # type: ignore[call-arg]
