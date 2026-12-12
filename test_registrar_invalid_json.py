from app import create_app
from app.services import sync_registrar
from unittest.mock import patch

app = create_app()

with app.app_context():

    class FakeResponse:
        def raise_for_status(self):
            pass

        def json(self):
            raise ValueError("Invalid JSON response")

    print("TESTING REGISTRAR INVALID JSON...")

    with patch("app.services.requests.get", return_value=FakeResponse()):
        try:
            sync_registrar()
        except RuntimeError as e:
            print("EXPECTED ERROR:", e)

    print("TEST FINISHED.")