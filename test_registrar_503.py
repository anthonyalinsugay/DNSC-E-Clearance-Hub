from app import create_app
from app.services import sync_registrar

app = create_app()

with app.app_context():
    for i in range(10):
        try:
            result = sync_registrar()
            print(f"Attempt {i + 1}: {result} students synced")
        except RuntimeError as e:
            print("EXPECTED ERROR:", e)
            break