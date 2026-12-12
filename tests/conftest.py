import pytest
from werkzeug.security import generate_password_hash
from app import create_app
from database import db
from app.models import User, Student


@pytest.fixture()
def app(tmp_path):
    database_path = tmp_path / "test.sqlite"
    app = create_app({
        "TESTING": True,
        "SECRET_KEY": "test-secret-key-for-tests-only",
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{database_path}",
        "REGISTRAR_API_KEY": "test-registrar-key",
        "IMPORT_HMAC_KEY": "test-import-key",
        "PUBLIC_BASE_URL": "http://localhost:5000",
    })
    with app.app_context():
        db.drop_all()
        db.create_all()
        db.session.add(Student(
            student_id="2026-12345", full_name="Test Student",
            program="BSIT", year_level="3", email="student@example.edu.ph",
            registrar_status="ENROLLED"
        ))
        db.session.add_all([
            User(username="student", password_hash=generate_password_hash("student-pass-123", method="pbkdf2:sha256"), role="student", student_id="2026-12345"),
            User(username="library", password_hash=generate_password_hash("library-pass-123", method="pbkdf2:sha256"), role="library_staff"),
            User(username="accounting", password_hash=generate_password_hash("accounting-pass-123", method="pbkdf2:sha256"), role="accounting_staff"),
            User(username="registrar", password_hash=generate_password_hash("registrar-pass-123", method="pbkdf2:sha256"), role="registrar_staff"),
        ])
        db.session.commit()
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app):
    return app.test_client()


def login(client, username, password):
    return client.post("/login", data={"username": username, "password": password}, follow_redirects=True)
