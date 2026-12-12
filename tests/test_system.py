import hashlib
import hmac
import json
import time
from pathlib import Path

from app.models import ClearanceRecord, ProcessedManifest
from app.qr_service import create_qr_token, verify_qr_token
from app.services import verify_manifest, consume_manifest
from database import db


def login(client, username, password):
    return client.post("/login", data={"username": username, "password": password}, follow_redirects=True)


def test_home_page_loads(client):
    assert client.get("/").status_code == 200


def test_health_endpoint_is_public(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json["status"] == "ok"


def test_dashboard_requires_login(client):
    assert client.get("/dashboard").status_code == 302


def test_student_can_login_and_see_student_dashboard(client):
    response = login(client, "student", "student-pass-123")

    assert response.status_code == 200
    assert b"Dashboard Overview" in response.data
    assert b"Student Clearance Portal" in response.data


def test_student_clearance_endpoint_returns_own_records(client):
    login(client, "student", "student-pass-123")
    response = client.get("/api/clearance")
    assert response.status_code == 200
    assert response.json["student_id"] == "2026-12345"


def test_student_cannot_access_staff_student_list(client):
    login(client, "student", "student-pass-123")
    assert client.get("/api/students").status_code == 403


def test_library_staff_cannot_update_accounting_record(client):
    login(client, "library", "library-pass-123")
    response = client.post("/api/clearance/2026-12345/accounting", json={"status": "CLEARED"})
    assert response.status_code == 403


def test_invalid_clearance_status_is_rejected(client):
    login(client, "library", "library-pass-123")
    response = client.post("/api/clearance/2026-12345/library", json={"status": "APPROVED"})
    assert response.status_code == 400


def test_library_staff_can_update_own_office(client, app):
    login(client, "library", "library-pass-123")
    response = client.post("/api/clearance/2026-12345/library", json={"status": "HOLD", "reason": "Book not returned"})
    assert response.status_code == 200
    with app.app_context():
        row = ClearanceRecord.query.filter_by(student_id="2026-12345", office="library").first()
        assert row.status == "HOLD"
        assert row.reason == "Book not returned"


def test_staff_reason_length_is_validated(client):
    login(client, "library", "library-pass-123")
    response = client.post("/api/clearance/2026-12345/library", json={"status": "HOLD", "reason": "x" * 256})
    assert response.status_code == 400


def test_registrar_can_download_masked_csv_report(client):
    login(client, "registrar", "registrar-pass-123")
    response = client.get("/api/reports/students.csv")
    assert response.status_code == 200
    assert b"2026-*****" in response.data
    assert b"2026-12345" not in response.data


def test_registrar_json_report_masks_student_id(client):
    login(client, "registrar", "registrar-pass-123")
    response = client.get("/api/reports/students.json")
    assert response.status_code == 200
    assert response.json[0]["student_id"] == "2026-*****"


def test_qr_token_is_valid_and_tampering_is_rejected(app):
    with app.app_context():
        token = create_qr_token("2026-12345")
        assert verify_qr_token(token)["student_id"] == "2026-12345"
        assert verify_qr_token(token + "x") is None


def test_qr_token_from_future_is_rejected(app):
    with app.app_context():
        payload = json.dumps({"student_id": "2026-12345", "issued_at": int(time.time()) + 3600}, separators=(",", ":"), sort_keys=True).encode()
        import base64
        encoded = base64.urlsafe_b64encode(payload).decode().rstrip("=")
        signature = hmac.new(app.config["SECRET_KEY"].encode(), payload, hashlib.sha256).digest()
        encoded_signature = base64.urlsafe_b64encode(signature).decode().rstrip("=")
        assert verify_qr_token(encoded + "." + encoded_signature) is None


def test_expired_qr_token_is_rejected(app):
    with app.app_context():
        payload = json.dumps(
            {
                "student_id": "2026-12345",
                "issued_at": int(time.time()) - 86401
            },
            separators=(",", ":"),
            sort_keys=True
        ).encode()

        import base64
        encoded = base64.urlsafe_b64encode(payload).decode().rstrip("=")
        signature = hmac.new(
            app.config["SECRET_KEY"].encode(),
            payload,
            hashlib.sha256
        ).digest()
        encoded_signature = base64.urlsafe_b64encode(signature).decode().rstrip("=")

        assert verify_qr_token(encoded + "." + encoded_signature) is None


def test_manifest_signature_and_file_hash_are_checked(app, tmp_path):
    source = tmp_path / "valid.csv"
    source.write_text("id,value\n1,ok\n", encoding="utf-8")
    manifest = {"file": source.name, "sha256": hashlib.sha256(source.read_bytes()).hexdigest(), "nonce": "nonce-test-001"}
    body = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
    manifest["signature"] = hmac.new(b"test-import-key", body, hashlib.sha256).hexdigest()
    Path(str(source) + ".manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    with app.app_context():
        nonce = verify_manifest(source)
        assert nonce == "nonce-test-001"
        consume_manifest(source, nonce)
        try:
            verify_manifest(source)
            assert False, "replayed manifest should be rejected"
        except ValueError as exc:
            assert "replayed" in str(exc)


def test_manifest_rejects_tampered_file(app, tmp_path):
    source = tmp_path / "tampered.csv"
    source.write_text("id,value\n1,original\n", encoding="utf-8")
    manifest = {"file": source.name, "sha256": hashlib.sha256(source.read_bytes()).hexdigest(), "nonce": "nonce-test-002"}
    body = json.dumps(manifest, sort_keys=True, separators=(",", ":")).encode()
    manifest["signature"] = hmac.new(b"test-import-key", body, hashlib.sha256).hexdigest()
    Path(str(source) + ".manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    source.write_text("id,value\n1,changed\n", encoding="utf-8")
    with app.app_context():
        try:
            verify_manifest(source)
            assert False, "tampered source should be rejected"
        except ValueError as exc:
            assert "hash mismatch" in str(exc)


def test_hold_update_requires_reason(client):
    login(client, "library", "library-pass-123")
    response = client.post("/api/clearance/2026-12345/library", json={"status": "HOLD", "reason": "   "})
    assert response.status_code == 400
    assert "reason is required" in response.json["error"]


def test_update_rejects_non_object_json(client):
    login(client, "library", "library-pass-123")
    response = client.post("/api/clearance/2026-12345/library", data='["CLEARED"]', content_type="application/json")
    assert response.status_code == 400


def test_me_endpoint_returns_authenticated_role(client):
    login(client, "student", "student-pass-123")
    response = client.get("/api/me")
    assert response.status_code == 200
    assert response.json["role"] == "student"
    assert response.json["student"]["student_id"] == "2026-*****"
