
from getpass import getpass
from werkzeug.security import generate_password_hash
from app import create_app
from app.models import User
from database import db

app = create_app()

with app.app_context():
    print("\n=== CREATE STAFF ACCOUNT ===")
    print("1. Library Staff")
    print("2. Accounting Staff")
    print("3. Registrar Staff")

    choice = input("Select account type (1-3): ").strip()

    roles = {
        "1": "library_staff",
        "2": "accounting_staff",
        "3": "registrar_staff"
    }

    if choice not in roles:
        raise SystemExit("Invalid account type.")

    role = roles[choice]

    username = input("Staff username: ").strip()
    password = getpass("Staff password (8+ characters): ")
    confirm = getpass("Confirm password: ")

    if not username or len(password) < 8:
        raise SystemExit(
            "Username required; password must be at least 8 characters."
        )

    if password != confirm:
        raise SystemExit("Passwords do not match.")

    if User.query.filter_by(username=username).first():
        raise SystemExit("Username already exists.")

    db.session.add(User(
        username=username,
        password_hash=generate_password_hash(password, method="pbkdf2:sha256"),
        role=role
    ))

    db.session.commit()

    print(f"\n{username} created successfully!")
    print(f"Assigned role: {role}")
