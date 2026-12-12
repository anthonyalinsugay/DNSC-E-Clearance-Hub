import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()
BASE_DIR = Path(__file__).resolve().parent

class Config:
    SECRET_KEY = os.getenv("FLASK_SECRET_KEY", "local-development-only-change-me")
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'dnsc_clearance.db'}")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    REGISTRAR_BASE_URL = os.getenv("REGISTRAR_BASE_URL", "http://127.0.0.1:8001/api/v1")
    REGISTRAR_API_KEY = os.getenv("REGISTRAR_API_KEY", "")
    TEMP_STUDENT_PASSWORD = os.getenv("TEMP_STUDENT_PASSWORD", "")
    IMPORT_HMAC_KEY = os.getenv("IMPORT_HMAC_KEY", "")
    NAGER_COUNTRY = os.getenv("NAGER_COUNTRY", "PH")
    PUBLIC_BASE_URL = os.getenv("PUBLIC_BASE_URL", "http://127.0.0.1:5000").rstrip("/")
    CLEARANCE_WORKING_DAYS = int(os.getenv("CLEARANCE_WORKING_DAYS", "10"))
