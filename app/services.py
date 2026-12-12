import hashlib, hmac, json, os, csv, xml.etree.ElementTree as ET
from decimal import Decimal, InvalidOperation
from pathlib import Path
import requests
from flask import current_app
from app.models import Student, ClearanceRecord, ImportReject, ProcessedManifest
from database import db
from werkzeug.security import generate_password_hash
from app.models import User


def sync_registrar():
    base = current_app.config["REGISTRAR_BASE_URL"].rstrip("/")
    key = current_app.config["REGISTRAR_API_KEY"]
    temp_password = current_app.config.get("TEMP_STUDENT_PASSWORD", "")

    if not key:
        raise RuntimeError("REGISTRAR_API_KEY is missing from .env")

    if not temp_password:
        raise RuntimeError("TEMP_STUDENT_PASSWORD is missing from .env")

    page, count = 1, 0

    while True:
        try:
            response = requests.get(
                f"{base}/students",
                params={"page": page, "size": 20},
                headers={"X-API-Key": key},
                timeout=5
            )
            response.raise_for_status()
            payload = response.json()

            if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
                raise ValueError("Registrar response must contain a data list")

        except (requests.RequestException, ValueError) as exc:
            raise RuntimeError(f"Registrar request failed: {exc}") from exc

        for item in payload.get("data", []):
            if not isinstance(item, dict):
                continue

            sid = str(item.get("student_id", ""))

            if len(sid) != 10 or sid[4] != "-" or not sid.replace("-", "").isdigit():
                continue

            full = f'{item.get("last_name","")}, {item.get("first_name","")} {item.get("middle_initial","")}.'.strip()
            email = (item.get("email") or "").strip()

            student = db.session.get(Student, sid)

            if student is None:
                student = Student(
                    student_id=sid,
                    full_name=full,
                    program=item.get("program_name") or item.get("program_code", ""),
                    year_level=str(item.get("year_level", "")),
                    email=email,
                    registrar_status=item.get("status", "ENROLLED")
                )
                db.session.add(student)

            else:
                student.full_name = full
                student.program = item.get("program_name") or item.get("program_code", "")
                student.year_level = str(item.get("year_level", ""))
                student.email = email
                student.registrar_status = item.get("status", "ENROLLED")

            # Create an account only if this student has none.
            existing_account = User.query.filter_by(student_id=sid).first()

            if not existing_account and email:
                # Avoid using an email already assigned to another account.
                email_exists = User.query.filter(
                    db.func.lower(User.username) == email.lower()
                ).first()

                if not email_exists:
                    new_account = User(
                        username=email,
                        password_hash=generate_password_hash(temp_password),
                        role="student",
                        student_id=sid,
                        must_change_password=True
                    )
                    db.session.add(new_account)

            count += 1

        db.session.commit()

        if not payload.get("has_next"):
            break

        page += 1

    return count


def verify_manifest(path):
    """Validate a signed manifest and file bytes without consuming its nonce."""
    key_text = current_app.config.get("IMPORT_HMAC_KEY", "")
    if not key_text:
        raise ValueError("IMPORT_HMAC_KEY is missing from .env")
    manifest_path = Path(str(path) + ".manifest.json")
    if not manifest_path.is_file():
        raise ValueError("manifest file is missing")
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError("manifest is unreadable or invalid JSON") from exc
    if not isinstance(manifest, dict):
        raise ValueError("manifest must be a JSON object")
    if manifest.get("file") != Path(path).name:
        raise ValueError("manifest filename does not match source file")
    nonce = manifest.get("nonce")
    if not isinstance(nonce, str) or not nonce.strip() or len(nonce) > 100:
        raise ValueError("manifest nonce is missing or invalid")
    if ProcessedManifest.query.filter_by(nonce=nonce).first():
        raise ValueError("replayed manifest nonce")
    body = json.dumps({k: v for k, v in manifest.items() if k != "signature"},
                      sort_keys=True, separators=(",", ":")).encode()
    expected = hmac.new(key_text.encode(), body, hashlib.sha256).hexdigest()
    supplied = manifest.get("signature", "")
    if not isinstance(supplied, str) or not hmac.compare_digest(expected, supplied):
        raise ValueError("manifest signature invalid")
    digest = hashlib.sha256(Path(path).read_bytes()).hexdigest()
    if not hmac.compare_digest(digest, str(manifest.get("sha256", ""))):
        raise ValueError("file hash mismatch")
    return nonce


def consume_manifest(path, nonce):
    """Record a nonce only after the corresponding import completed."""
    db.session.add(ProcessedManifest(nonce=nonce, filename=Path(path).name))
    db.session.commit()

def reject(path, row, reason):
    db.session.add(ImportReject(source_file=Path(path).name, row_number=row, reason=reason))
    db.session.commit()

def import_accounting(path):
    nonce = verify_manifest(path)
    accepted = 0
    seen = set()
    required = {"StudentNo", "Name", "Term", "Assessed", "Paid", "Balance", "LastPaymentDate"}
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or len(reader.fieldnames) != len(required) or set(reader.fieldnames) != required:
            raise ValueError("Accounting CSV headers do not match the approved field list")
        for n, row in enumerate(reader, start=2):
            if None in row:
                reject(path, n, "unexpected extra CSV column")
                continue
            sid = (row.get("StudentNo") or "").strip()
            try:
                if not sid or len(sid) != 10 or sid[4] != "-" or not sid.replace("-", "").isdigit():
                    raise ValueError("invalid student ID format")
                if sid in seen:
                    raise ValueError("duplicate student record in Accounting CSV")
                seen.add(sid)
                student = db.session.get(Student, sid)
                if not student:
                    raise ValueError("student not in Registrar masterlist")
                assessed = Decimal((row.get("Assessed") or "").replace(",", "").strip())
                paid = Decimal((row.get("Paid") or "").replace(",", "").strip())
                balance = Decimal((row.get("Balance") or "").replace(",", "").strip())
                if min(assessed, paid, balance) < 0:
                    raise ValueError("negative amount is not allowed")
                if paid > assessed:
                    raise ValueError("paid amount cannot exceed assessed amount")
                if assessed - paid != balance:
                    raise ValueError("balance does not match assessed minus paid")
                payment_date = (row.get("LastPaymentDate") or "").strip()
                if payment_date:
                    from datetime import datetime
                    datetime.strptime(payment_date, "%Y-%m-%d")
            except (InvalidOperation, ValueError) as exc:
                reject(path, n, str(exc))
                continue
            upsert(sid, "accounting", "CLEARED" if balance == 0 else "HOLD",
                   None if balance == 0 else f"Outstanding balance: {balance:.2f}")
            accepted += 1
    consume_manifest(path, nonce)
    return accepted

def import_library(path):
    nonce = verify_manifest(path); accepted=0
    root=ET.parse(path).getroot()
    seen=set()
    allowed_tags = {"name", "studentNo", "program", "yearLevel", "email", "lastBorrowed", "unreturnedBooks", "unpaidFines"}
    for n, node in enumerate(root.findall("borrower"), start=1):
        sid=(node.findtext("studentNo") or "").strip()
        try:
            if set(child.tag for child in node) - allowed_tags:
                raise ValueError("unexpected XML field")
            if not sid or len(sid) != 10 or sid[4] != "-" or not sid.replace("-", "").isdigit():
                raise ValueError("invalid student ID format")
            if sid in seen: raise ValueError("duplicate borrower record")
            seen.add(sid)
            if not db.session.get(Student, sid): raise ValueError("student not in Registrar masterlist")
            if not (node.findtext("name") or "").strip(): raise ValueError("borrower name is required")
            if not (node.findtext("program") or "").strip(): raise ValueError("program is required")
            last_borrowed = (node.findtext("lastBorrowed") or "").strip()
            if last_borrowed:
                from datetime import datetime
                datetime.strptime(last_borrowed, "%m/%d/%Y")
            books=int(node.findtext("unreturnedBooks") or "0")
            fines=Decimal(node.findtext("unpaidFines") or "0")
            if books < 0 or fines < 0: raise ValueError("negative books or fines")
            if books or fines: status, reason="HOLD", f"Unreturned books: {books}; unpaid fines: {fines:.2f}"
            else: status, reason="CLEARED", None
        except (ValueError, InvalidOperation) as exc:
            reject(path, n, str(exc)); continue
        upsert(sid, "library", status, reason); accepted+=1
    consume_manifest(path, nonce)
    return accepted

def upsert(sid, office, status, reason):
    row=ClearanceRecord.query.filter_by(student_id=sid, office=office).first()
    if row is None: row=ClearanceRecord(student_id=sid, office=office); db.session.add(row)
    row.status, row.reason=status, reason
    db.session.commit()

from datetime import date


def get_public_holidays(year=None):
    """
    Get public holidays from local cache.
    If no cache exists, download from Nager.Date.
    """

    if year is None:
        year = date.today().year

    country = current_app.config.get("NAGER_COUNTRY", "PH")

    project_folder = Path(current_app.root_path).parent
    cache_folder = project_folder / "data" / "holidays"
    cache_folder.mkdir(parents=True, exist_ok=True)

    cache_file = cache_folder / f"{country}_{year}.json"

    # 1. CHECK LOCAL CACHE FIRST
    if cache_file.is_file():
        try:
            with open(cache_file, "r", encoding="utf-8") as file:
                holidays = json.load(file)

            if isinstance(holidays, list):
                return holidays

        except (OSError, json.JSONDecodeError):
            current_app.logger.warning(
                "Holiday cache could not be read."
            )

    # 2. DOWNLOAD FROM NAGER.DATE IF CACHE IS MISSING
    url = (
        f"https://date.nager.at/api/v3/"
        f"PublicHolidays/{year}/{country}"
    )

    try:
        response = requests.get(url, timeout=5)
        response.raise_for_status()

        holidays = response.json()

        if not isinstance(holidays, list):
            raise ValueError("Invalid Nager.Date response.")

        # 3. SAVE HOLIDAYS LOCALLY
        temporary_file = cache_file.with_suffix(".tmp")

        with open(temporary_file, "w", encoding="utf-8") as file:
            json.dump(
                holidays,
                file,
                ensure_ascii=False,
                indent=4
            )

        temporary_file.replace(cache_file)

        return holidays

    except (requests.RequestException, ValueError, OSError) as exc:
        raise RuntimeError(
            f"No local holiday data is available for {year}. "
            f"Nager.Date request failed: {exc}"
        ) from exc


def refresh_public_holidays(year=None):
    """
    Force an update from Nager.Date and save it locally.
    Internet connection is required for this function.
    """

    if year is None:
        year = date.today().year

    country = current_app.config.get("NAGER_COUNTRY", "PH")

    url = (
        f"https://date.nager.at/api/v3/"
        f"PublicHolidays/{year}/{country}"
    )

    try:
        response = requests.get(url, timeout=5)
        response.raise_for_status()

        holidays = response.json()

        if not isinstance(holidays, list):
            raise ValueError("Invalid Nager.Date response.")

        project_folder = Path(current_app.root_path).parent
        cache_folder = project_folder / "data" / "holidays"
        cache_folder.mkdir(parents=True, exist_ok=True)

        cache_file = cache_folder / f"{country}_{year}.json"
        temporary_file = cache_file.with_suffix(".tmp")

        with open(temporary_file, "w", encoding="utf-8") as file:
            json.dump(
                holidays,
                file,
                ensure_ascii=False,
                indent=4
            )

        temporary_file.replace(cache_file)

        return len(holidays)

    except (requests.RequestException, ValueError, OSError) as exc:
        raise RuntimeError(
            f"Unable to update holiday data: {exc}"
        ) from exc


def calculate_working_day_deadline(start_date, working_days=None):
    """
    Calculate working days excluding weekends and PH holidays.
    Uses locally cached holiday data.
    """

    from datetime import timedelta

    days = (
        current_app.config["CLEARANCE_WORKING_DAYS"]
        if working_days is None
        else working_days
    )

    if not isinstance(days, int) or not 1 <= days <= 365:
        raise ValueError(
            "working_days must be between 1 and 365"
        )

    holiday_cache = {}
    deadline = start_date
    counted = 0

    while counted < days:
        deadline += timedelta(days=1)

        if deadline.year not in holiday_cache:
            holiday_cache[deadline.year] = {
                date.fromisoformat(item["date"])
                for item in get_public_holidays(deadline.year)
                if isinstance(item, dict) and item.get("date")
            }

        if (
            deadline.weekday() < 5
            and deadline not in holiday_cache[deadline.year]
        ):
            counted += 1

    return deadline

