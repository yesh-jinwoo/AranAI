import uuid
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.api.v1.router import make_health
from app.core.config import Settings
from app.core.errors import error_response
from app.main import create_app
from app.schemas.chat import SendMessageRequest


def test_startup_and_health(app):
    paths = {route.path for route in app.routes}
    assert "/health" in paths
    assert "/api/v1/health" in paths
    response = make_health()
    assert response.status == "ok"
    assert response.database == "available"


def test_health_endpoints_http(app):
    client = TestClient(app)
    for path in ("/health", "/api/v1/health"):
        res = client.get(path)
        assert res.status_code == 200
        assert res.json() == {"status": "ok", "database": "available", "version": "0.1.0"}


def test_docs_availability_follows_debug_flag(tmp_path):
    app_prod = create_app(Settings(database_url=f"sqlite+pysqlite:///{tmp_path / 'prod.db'}", debug=False))
    assert TestClient(app_prod).get("/docs").status_code == 404

    app_dev = create_app(Settings(database_url=f"sqlite+pysqlite:///{tmp_path / 'dev.db'}", debug=True))
    assert TestClient(app_dev).get("/docs").status_code == 200


def test_invalid_endpoint_and_method_errors(app):
    client = TestClient(app)
    not_found = client.get("/api/v1/does-not-exist")
    assert not_found.status_code == 404
    assert not_found.json()["error"]["code"] == "not_found"

    method_not_allowed = client.post("/api/v1/health")
    assert method_not_allowed.status_code == 405
    assert method_not_allowed.json()["error"]["code"] == "method_not_allowed"


def test_unhandled_exception_hides_traceback(app):
    @app.get("/_test/boom")
    def boom():
        raise RuntimeError("secret internal failure")

    client = TestClient(app, raise_server_exceptions=False)
    res = client.get("/_test/boom")
    assert res.status_code == 500
    assert res.json() == {"error": {"code": "internal_error", "message": "An unexpected error occurred."}}
    assert "traceback" not in res.text.lower()
    assert "secret internal failure" not in res.text


def test_validation_error_handler_malformed_json_and_types(app):
    class Payload(BaseModel):
        item_id: uuid.UUID
        count: int

    @app.post("/_test/validate")
    def validate_ep(payload: Payload):
        return {"ok": True}

    client = TestClient(app)
    # Malformed JSON
    res_bad_json = client.post("/_test/validate", content="{bad json", headers={"Content-Type": "application/json"})
    assert res_bad_json.status_code == 422
    assert res_bad_json.json()["error"]["code"] == "request_validation"

    # Unsupported content type (plain text instead of JSON)
    res_plain = client.post("/_test/validate", content="hello", headers={"Content-Type": "text/plain"})
    assert res_plain.status_code == 422

    # Invalid UUID and type
    res_invalid = client.post("/_test/validate", json={"item_id": "not-a-uuid", "count": "abc"})
    assert res_invalid.status_code == 422
    assert res_invalid.json()["error"]["code"] == "request_validation"


def test_payload_size_limit_enforced(app):
    client = TestClient(app)
    limit = app.state.settings.max_request_bytes
    res = client.post("/api/v1/health", headers={"Content-Length": str(limit + 1)})
    assert res.status_code == 413
    assert res.json()["error"]["code"] == "payload_too_large"


def test_cors_restricted_to_approved_origins(app):
    client = TestClient(app)
    allowed = client.options(
        "/api/v1/health",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"},
    )
    assert allowed.headers.get("access-control-allow-origin") == "http://localhost:5173"

    disallowed = client.options(
        "/api/v1/health",
        headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "GET"},
    )
    assert disallowed.headers.get("access-control-allow-origin") is None


def test_database_unavailable_hides_credentials():
    bad_app = create_app(
        Settings(database_url="postgresql+psycopg://secret_user:secret_pass_123@127.0.0.1:59999/nonexistent", debug=False)
    )
    client = TestClient(bad_app)
    res = client.get("/api/v1/health")
    assert res.status_code == 503
    assert res.json()["error"]["code"] == "database_unavailable"
    assert "secret_pass_123" not in res.text
    assert "secret_user" not in res.text


def test_settings_rejects_wildcard_cors_and_bad_prefix():
    try:
        Settings(cors_allowed_origins=("*",))
    except ValueError:
        pass
    else:
        raise AssertionError("wildcard CORS must be rejected")

    try:
        Settings(api_v1_prefix="/")
    except ValueError:
        pass
    else:
        raise AssertionError("root API prefix must be rejected")


def test_safe_not_found_error(app):
    assert app.exception_handlers
    response = error_response(404, "not_found", "The requested resource was not found.")
    assert response.status_code == 404
    assert b"traceback" not in response.body.lower()


def test_request_schema_validation_rejects_sensitive_data():
    try:
        SendMessageRequest(clientMessageId="msg_1", content="My OTP is 123456", pendingField=None)
    except ValueError as exc:
        assert "OTP" in str(exc)
    else:
        raise AssertionError("sensitive input must be rejected")


def test_request_schema_rejects_unknown_fields():
    try:
        SendMessageRequest(clientMessageId="msg_1", content="A normal incident description", unexpected=True)
    except ValueError as exc:
        assert "extra_forbidden" in str(exc)
    else:
        raise AssertionError("unknown input must be rejected")
