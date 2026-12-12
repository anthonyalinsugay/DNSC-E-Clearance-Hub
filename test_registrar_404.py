from app import create_app
from app.services import sync_registrar

app = create_app()

with app.app_context():
    app.config["REGISTRAR_API_KEY"] = "wrong-test-key"

    try:
        sync_registrar()
    except RuntimeError as e:
        print("EXPECTED ERROR:", e)