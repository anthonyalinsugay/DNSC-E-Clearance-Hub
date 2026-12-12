import hashlib
import hmac
import json
import time
import base64
import qrcode

from io import BytesIO
from flask import current_app


def create_qr_token(student_id):
    payload = {
        "student_id": student_id,
        "issued_at": int(time.time())
    }

    payload_bytes = json.dumps(
        payload, separators=(",", ":"), sort_keys=True
    ).encode("utf-8")

    secret = current_app.config["SECRET_KEY"].encode("utf-8")

    signature = hmac.new(
        secret, payload_bytes, hashlib.sha256
    ).digest()

    encoded_payload = base64.urlsafe_b64encode(
        payload_bytes
    ).decode("utf-8").rstrip("=")

    encoded_signature = base64.urlsafe_b64encode(
        signature
    ).decode("utf-8").rstrip("=")

    return f"{encoded_payload}.{encoded_signature}"


def verify_qr_token(token):
    try:
        encoded_payload, encoded_signature = token.split(".")

        payload_bytes = base64.urlsafe_b64decode(
            encoded_payload + "=" * (-len(encoded_payload) % 4)
        )

        supplied_signature = base64.urlsafe_b64decode(
            encoded_signature + "=" * (-len(encoded_signature) % 4)
        )

        secret = current_app.config["SECRET_KEY"].encode("utf-8")

        expected_signature = hmac.new(
            secret, payload_bytes, hashlib.sha256
        ).digest()

        if not hmac.compare_digest(
            expected_signature, supplied_signature
        ):
            return None

        payload = json.loads(payload_bytes.decode("utf-8"))

        issued_at = int(payload["issued_at"])
        now = int(time.time())
        if issued_at > now + 60 or now - issued_at > 86400:
            return None
        if not isinstance(payload.get("student_id"), str) or not payload["student_id"]:
            return None

        return payload

    except (ValueError, KeyError, TypeError, json.JSONDecodeError):
        return None

def generate_qr_image(token):
    verification_url = (
        f"{current_app.config['PUBLIC_BASE_URL']}"
        f"/api/qr/verify/{token}"
    )

    qr = qrcode.QRCode(
        version=1,
        box_size=10,
        border=4
    )

    qr.add_data(verification_url)
    qr.make(fit=True)

    image = qr.make_image(
        fill_color="black",
        back_color="white"
    )

    output = BytesIO()
    image.save(output, format="PNG")
    output.seek(0)

    return output