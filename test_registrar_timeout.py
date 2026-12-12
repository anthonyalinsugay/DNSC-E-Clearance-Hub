from app import create_app
from app.services import sync_registrar
from unittest.mock import patch
import requests

app = create_app()

with app.app_context():

    print("TESTING REGISTRAR TIMEOUT...")

    with patch(
        "app.services.requests.get",
        side_effect=requests.exceptions.Timeout("Connection timed out")
    ):
        try:
            sync_registrar()
        except RuntimeError as e:
            print("EXPECTED ERROR:", e)

    print("TEST FINISHED.")