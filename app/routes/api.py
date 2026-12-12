from flask import (Blueprint, jsonify, request, current_app, Response, send_file, render_template)
from flask_login import login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from app.models import User
from functools import wraps
from datetime import date
from database import db
from app.models import (User, Student, ClearanceRecord, BookBorrowing, LibraryFine, record_activity)
from app.services import get_public_holidays, calculate_working_day_deadline
from app.qr_service import (create_qr_token, generate_qr_image, verify_qr_token)
import csv
import io
import base64


api_bp = Blueprint("api", __name__)


# -----------------------------
# ROLE PERMISSION DECORATOR
# -----------------------------

def role_required(*roles):
    def decorator(fn):
        @wraps(fn)
        @login_required
        def wrapped(*args, **kwargs):
            if current_user.role not in roles:
                return jsonify({"error": "forbidden"}), 403

            return fn(*args, **kwargs)

        return wrapped

    return decorator


# -----------------------------
# HELPER FUNCTIONS
# -----------------------------

def mask_id(value):
    if value and "-" in value:
        return value[:4] + "-*****"

    return "****"


def get_office_status(student_id):
    records = ClearanceRecord.query.filter_by(
        student_id=student_id
    ).all()

    statuses = {
        "library": "PENDING",
        "accounting": "PENDING"
    }

    for record in records:
        if record.office in statuses:
            statuses[record.office] = record.status

    return statuses


def get_overall_status(statuses):
    if all(
        statuses.get(office) == "CLEARED"
        for office in ("library", "accounting")
    ):
        return "CLEARED"

    return "HOLD"


# -----------------------------
# HEALTH CHECK
# -----------------------------

@api_bp.get("/health")
def health():
    return jsonify({"status": "ok"})


# -----------------------------
# PUBLIC HOLIDAYS
# -----------------------------

@api_bp.get("/holidays")
def holidays():
    year_text = request.args.get("year")

    try:
        year = int(year_text) if year_text else None
        if year is not None and not 2000 <= year <= 2100:
            raise ValueError
    except (ValueError, TypeError):
        return jsonify({"error": "Invalid year"}), 400

    try:
        results = get_public_holidays(year)

        return jsonify({
            "country": current_app.config["NAGER_COUNTRY"],
            "year": year or date.today().year,
            "holidays": results
        })

    except RuntimeError as exc:
        return jsonify({"error": str(exc)}), 502


# -----------------------------
# AUTHENTICATED USER PROFILE
# Students and staff members
# -----------------------------


@api_bp.get("/me")
@role_required("student", "library_staff", "accounting_staff", "registrar_staff")
def me():
    """Return the authenticated account's profile and role."""
    result = {
        "username": current_user.username,
        "role": current_user.role
    }

    if current_user.role == "student":
        student = db.session.get(Student, current_user.student_id)

        if not student:
            return jsonify({"error": "Student profile not found."}), 404

        statuses = get_office_status(student.student_id)

        result["student"] = {
            "student_id": mask_id(student.student_id),
            "full_name": student.full_name,
            "program": student.program,
            "year_level": student.year_level,
            "email": student.email,
            "profile_picture": current_user.profile_picture,
            "registrar_status": student.registrar_status,
            "offices": statuses,
            "overall_status": get_overall_status(statuses)
        }

    return jsonify(result)


# -----------------------------
# REVEAL AUTHENTICATED STUDENT ID
# -----------------------------

@api_bp.get("/me/student-id")
@role_required("student")
def reveal_student_id():
    """Return the authenticated student's own Student ID."""

    student = db.session.get(Student, current_user.student_id)

    if not student:
        return jsonify({"error": "Student profile not found."}), 404

    return jsonify({
        "student_id": student.student_id
    })


# -----------------------------
# STUDENT ACCOUNT SETTINGS
# -----------------------------

@api_bp.post("/me/change-username")
@role_required("student")
def change_username():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Invalid request data."}), 400

    username = data.get("username", "").strip()
    current_password = data.get("current_password", "")

    if not username or len(username) > 60:
        return jsonify({
            "error": "Username must contain 1 to 60 characters."
        }), 400

    if not current_password:
        return jsonify({
            "error": "Current password is required."
        }), 400

    if not check_password_hash(current_user.password_hash, current_password):
        return jsonify({
            "error": "Current password is incorrect."
        }), 401

    existing = User.query.filter(
        User.username == username,
        User.id != current_user.id
    ).first()

    if existing:
        return jsonify({
            "error": "Username is already taken."
        }), 409

    old_username = current_user.username
    current_user.username = username

    db.session.commit()

    record_activity(
        current_user.id,
        "CHANGE_USERNAME",
        "Student changed their username."
    )

    return jsonify({
        "message": "Username updated successfully.",
        "username": current_user.username
    })


@api_bp.post("/me/change-password")
@role_required("student")
def change_password():

    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({"error": "Invalid request data."}), 400

    current_password = data.get("current_password", "")
    new_password = data.get("new_password", "")
    confirm_password = data.get("confirm_password", "")

    if not current_password or not new_password or not confirm_password:
        return jsonify({
            "error": "All password fields are required."
        }), 400

    if not check_password_hash(current_user.password_hash, current_password):
        return jsonify({
            "error": "Current password is incorrect."
        }), 401

    if len(new_password) < 8:
        return jsonify({
            "error": "New password must be at least 8 characters."
        }), 400

    if new_password != confirm_password:
        return jsonify({
            "error": "New passwords do not match."
        }), 400

    if check_password_hash(current_user.password_hash, new_password):
        return jsonify({
            "error": "New password must be different from your current password."
        }), 400

    current_user.password_hash = generate_password_hash(
        new_password,
        method="pbkdf2:sha256"
    )

    db.session.commit()

    record_activity(
        current_user.id,
        "CHANGE_PASSWORD",
        "Student changed their password."
    )

    return jsonify({
        "message": "Password updated successfully."
    })


# -----------------------------
# STUDENT LIST
# Staff members only
# -----------------------------


@api_bp.get("/students")
@role_required(
    "library_staff",
    "accounting_staff",
    "registrar_staff",
    "eclearance_staff"
)
def students():

    # Get search keyword
    search = request.args.get("q", "").strip()

    query = Student.query

    # Search by student ID or full name
    if search:
        query = query.filter(
            db.or_(
                Student.student_id.ilike(f"%{search}%"),
                Student.full_name.ilike(f"%{search}%")
            )
        )

    rows = query.order_by(Student.student_id).all()

    # Get clearance records
    if current_user.role == "library_staff":
        records = ClearanceRecord.query.filter_by(
            office="library"
        ).all()

    elif current_user.role == "accounting_staff":
        records = ClearanceRecord.query.filter_by(
            office="accounting"
        ).all()

    else:
        records = ClearanceRecord.query.all()

    # Group clearance records by student ID
    clearance_map = {}

    for record in records:
        if record.student_id not in clearance_map:
            clearance_map[record.student_id] = []

        clearance_map[record.student_id].append({
            "office": record.office,
            "status": record.status,
            "reason": record.reason
        })

    return jsonify([
        {
            "student_id": s.student_id,
            "full_name": s.full_name,
            "program": s.program,
            "year_level": s.year_level,
            "registrar_status": s.registrar_status,
            "clearances": clearance_map.get(
                s.student_id, []
            )
        }
        for s in rows
    ])



# ==========================================
# LIBRARY STUDENT FULL DETAILS
# LIBRARY STAFF ONLY
# ==========================================

@api_bp.get("/library/student/<student_id>/details")
@role_required("library_staff")
def library_student_details(student_id):

    student = Student.query.filter_by(
        student_id=student_id
    ).first()

    if not student:
        return jsonify({"error": "Student not found."}), 404

    clearance = ClearanceRecord.query.filter_by(
        student_id=student_id,
        office="library"
    ).first()

    imported_records = []

    if clearance and clearance.reason:
        imported_records = [
            {
                "index": index,
                "text": item.strip()
            }
            for index, item in enumerate(clearance.reason.split(";"))
            if item.strip()
        ]

    borrowed_books = BookBorrowing.query.filter_by(
        student_id=student_id,
        status="BORROWED"
    ).order_by(BookBorrowing.created_at.desc()).all()

    unpaid_fines = LibraryFine.query.filter_by(
        student_id=student_id,
        status="UNPAID"
    ).order_by(LibraryFine.created_at.desc()).all()

    return jsonify({
        "student_id": student.student_id,
        "full_name": student.full_name,
        "status": clearance.status if clearance else "PENDING",
        "imported_records": imported_records,
        "borrowed_books": [
            {
                "id": book.id,
                "book_title": book.book_title,
                "borrowed_date": book.borrowed_date.isoformat() if book.borrowed_date else None,
                "due_date": book.due_date.isoformat() if book.due_date else None
            }
            for book in borrowed_books
        ],
        "unpaid_fines": [
            {
                "id": fine.id,
                "amount": f"{fine.amount:.2f}",
                "reason": fine.reason
            }
            for fine in unpaid_fines
        ]
    })


# ==========================================
# CLEAR ONE IMPORTED LIBRARY RECORD
# ==========================================

@api_bp.post("/library/student/<student_id>/clear-imported")
@role_required("library_staff")
def clear_imported_library_record(student_id):

    body = request.get_json(silent=True) or {}
    index = body.get("index")

    if not isinstance(index, int) or isinstance(index, bool) or index < 0:
        return jsonify({"error": "Invalid record selection."}), 400

    clearance = ClearanceRecord.query.filter_by(
        student_id=student_id,
        office="library"
    ).first()

    if not clearance or not clearance.reason:
        return jsonify({"error": "No imported records found."}), 404

    records = [
        item.strip()
        for item in clearance.reason.split(";")
        if item.strip()
    ]

    if index >= len(records):
        return jsonify({"error": "Record not found. Refresh and try again."}), 404

    removed_record = records.pop(index)

    clearance.reason = "; ".join(records) or None

    db.session.commit()

    return jsonify({
        "message": "Imported record cleared successfully.",
        "removed_record": removed_record,
        "remaining_records": records
    })


# ==========================================
# UPDATE LIBRARY STATUS FROM DETAILS MODAL
# ==========================================

@api_bp.post("/library/student/<student_id>/status")
@role_required("library_staff")
def update_library_status_from_modal(student_id):

    body = request.get_json(silent=True) or {}
    status = body.get("status")

    if status not in {"CLEARED", "HOLD"}:
        return jsonify({"error": "Invalid library status."}), 400

    student = Student.query.filter_by(
        student_id=student_id
    ).first()

    if not student:
        return jsonify({"error": "Student not found."}), 404

    clearance = ClearanceRecord.query.filter_by(
        student_id=student_id,
        office="library"
    ).first()

    if clearance is None:
        clearance = ClearanceRecord(
            student_id=student_id,
            office="library",
            status="PENDING"
        )
        db.session.add(clearance)

    if status == "CLEARED":

        remaining_imported = [
            item.strip()
            for item in (clearance.reason or "").split(";")
            if item.strip()
        ]

        borrowed_count = BookBorrowing.query.filter_by(
            student_id=student_id,
            status="BORROWED"
        ).count()

        unpaid_count = LibraryFine.query.filter_by(
            student_id=student_id,
            status="UNPAID"
        ).count()

        if remaining_imported or borrowed_count or unpaid_count:
            return jsonify({
                "error": "Clear all outstanding imported records, borrowed books, and unpaid fines before setting CLEARED."
            }), 409

    clearance.status = status

    db.session.commit()

    return jsonify({
        "message": "Library status updated successfully.",
        "status": clearance.status
    })



# -----------------------------
# VIEW CLEARANCE
# -----------------------------

@api_bp.get("/clearance")
@role_required(
    "student",
    "library_staff",
    "accounting_staff",
    "registrar_staff"
)


def clearance():

    if current_user.role == "student":
        sid = current_user.student_id
    else:
        sid = request.args.get("student_id", "")

    student = Student.query.filter_by(
        student_id=sid
    ).first()

    if not student:
        return jsonify({
            "error": "Valid student_id required"
        }), 400

    records = ClearanceRecord.query.filter_by(
        student_id=sid
    ).all()

    # Office staff can only see their own office record.
    if current_user.role == "library_staff":
        records = [
            r for r in records if r.office == "library"
        ]

    elif current_user.role == "accounting_staff":
        records = [
            r for r in records if r.office == "accounting"
        ]

    result = {
        "student_id": sid,
        "records": [
            {
                "office": r.office,
                "status": r.status,
                "reason": r.reason
            }
            for r in records
        ]
    }

    # Record activity only when a student views their own clearance.
    if current_user.role == "student":
        record_activity(
            current_user.id,
            "VIEW_CLEARANCE",
            "Viewed their own clearance status."
        )

    return jsonify(result)


# -----------------------------
# UPDATE OFFICE CLEARANCE
# Library and Accounting only
# -----------------------------

@api_bp.post("/clearance/<student_id>/<office>")
@role_required("library_staff", "accounting_staff")
def update_clearance(student_id, office):

    allowed_office = {
        "library_staff": "library",
        "accounting_staff": "accounting"
    }

    assigned_office = allowed_office[current_user.role]

    if office != assigned_office:
        return jsonify({
            "error": "You cannot update another office's records."
        }), 403

    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify({"error": "A JSON object is required."}), 400

    status = body.get("status")
    reason_value = body.get("reason", "")
    if reason_value is not None and not isinstance(reason_value, str):
        return jsonify({"error": "Reason must be text."}), 400
    reason = (reason_value or "").strip()
    if len(reason) > 255:
        return jsonify({"error": "Reason must be 255 characters or fewer."}), 400

    if status not in {"CLEARED", "HOLD"}:
        return jsonify({
            "error": "Status must be CLEARED or HOLD."
        }), 400
    if status == "HOLD" and not reason:
        return jsonify({"error": "A reason is required when status is HOLD."}), 400

    student = Student.query.filter_by(
        student_id=student_id
    ).first()

    if not student:
        return jsonify({
            "error": "Student not found."
        }), 404

    row = ClearanceRecord.query.filter_by(
        student_id=student_id,
        office=office
    ).first()

    if row is None:
        row = ClearanceRecord(
            student_id=student_id,
            office=office
        )
        db.session.add(row)

    row.status = status
    row.reason = reason or None

    db.session.commit()

    return jsonify({
        "message": "Clearance record updated.",
        "student_id": student_id,
        "office": office,
        "status": status
    })


# -----------------------------
# REGISTRAR CSV REPORT
# -----------------------------

@api_bp.get("/reports/students.csv")
@role_required("registrar_staff")
def report_csv():

    output = io.StringIO()
    writer = csv.writer(output)

    writer.writerow([
        "student_id",
        "full_name",
        "program",
        "library_status",
        "accounting_status",
        "overall_status"
    ])

    students_list = Student.query.order_by(
        Student.student_id
    ).all()

    for student in students_list:
        statuses = get_office_status(student.student_id)

        overall = get_overall_status(statuses)

        writer.writerow([
            mask_id(student.student_id),
            student.full_name,
            student.program,
            statuses["library"],
            statuses["accounting"],
            overall
        ])

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={
            "Content-Disposition":
            "attachment; filename=clearance_report.csv"
        }
    )


# -----------------------------
# REGISTRAR JSON REPORT
# -----------------------------

@api_bp.get("/reports/students.json")
@role_required("registrar_staff")
def report_json():
    output = []
    for student in Student.query.order_by(Student.student_id).all():
        statuses = get_office_status(student.student_id)
        output.append({
            "student_id": mask_id(student.student_id),
            "full_name": student.full_name,
            "program": student.program,
            "library_status": statuses["library"],
            "accounting_status": statuses["accounting"],
            "overall_status": get_overall_status(statuses)
        })
    return jsonify(output)


# -----------------------------
# WORKING-DAY DEADLINE CALCULATOR
# -----------------------------

@api_bp.get("/deadlines/calculate")
@role_required("student", "library_staff", "accounting_staff", "registrar_staff")
def deadline_calculator():
    start_text = request.args.get("start_date", "")
    try:
        start_date = date.fromisoformat(start_text)
    except ValueError:
        return jsonify({"error": "Provide start_date in YYYY-MM-DD format."}), 400
    days_text = request.args.get("working_days")
    try:
        days = int(days_text) if days_text else current_app.config["CLEARANCE_WORKING_DAYS"]
        if not 1 <= days <= 365:
            raise ValueError
        deadline = calculate_working_day_deadline(start_date, days)
    except ValueError as exc:
        return jsonify({"error": str(exc) or "working_days must be between 1 and 365."}), 400
    except RuntimeError as exc:
        return jsonify({"error": str(exc)}), 502
    return jsonify({"start_date": start_date.isoformat(), "working_days": days,
                    "deadline": deadline.isoformat(), "country": current_app.config["NAGER_COUNTRY"]})


# -----------------------------
# STUDENT QR GENERATION
# -----------------------------

@api_bp.get("/qr/generate")
@role_required("student")
def generate_clearance_qr():

    student_id = current_user.student_id

    student = Student.query.filter_by(
        student_id=student_id
    ).first()

    if not student:
        return jsonify({
            "error": "Student not found."
        }), 404

    offices = get_office_status(student_id)
    overall_status = get_overall_status(offices)

    if overall_status != "CLEARED":
        return jsonify({
            "error": "QR Clearance Slip is only available when both offices are CLEARED.",
            "overall_status": overall_status,
            "offices": offices
        }), 403

    token = create_qr_token(student_id)
    qr_image = generate_qr_image(token)

    return send_file(
        qr_image,
        mimetype="image/png",
        download_name="clearance_qr.png"
    )


# -----------------------------
# PUBLIC QR VERIFICATION
# Read-only verification page
# -----------------------------

@api_bp.get("/qr/verify/<token>")
def verify_clearance_qr(token):

    payload = verify_qr_token(token)

    if not payload:
        return jsonify({
            "verified": False,
            "message": "Invalid or expired QR code."
        }), 401

    student_id = payload.get("student_id")

    student = Student.query.filter_by(
        student_id=student_id
    ).first()

    if not student:
        return jsonify({
            "verified": False,
            "message": "Student not found."
        }), 404

    offices = get_office_status(student_id)

    is_cleared = (
        get_overall_status(offices) == "CLEARED"
    )

    return render_template(
        "qr_verification.html",
        is_cleared=is_cleared,
        student_name=student.full_name,
        student_id=mask_id(student.student_id),
        offices=offices
    )


# -----------------------------
# STAFF QR SCANNER VERIFICATION
# Returns JSON for the staff scanner
# -----------------------------

@api_bp.get("/qr/scan/<token>")
@role_required("eclearance_staff")
def scan_clearance_qr(token):

    payload = verify_qr_token(token)

    if not payload:
        return jsonify({
            "verified": False,
            "message": "Invalid or expired QR code."
        }), 401

    student_id = payload.get("student_id")

    student = Student.query.filter_by(
        student_id=student_id
    ).first()

    if not student:
        return jsonify({
            "verified": False,
            "message": "Student not found."
        }), 404

    records = ClearanceRecord.query.filter_by(
        student_id=student_id
    ).all()

    clearances = [
        {
            "office": record.office,
            "status": record.status,
            "reason": record.reason
        }
        for record in records
    ]

    return jsonify({
        "verified": True,
        "message": "QR code verified successfully.",
        "student": {
            "student_id": student.student_id,
            "full_name": student.full_name,
            "program": student.program,
            "year_level": student.year_level,
            "registrar_status": student.registrar_status,
            "clearances": clearances
        }
    })



# -----------------------------
# STUDENT PRINTABLE QR PAGE
# -----------------------------


@api_bp.get("/qr/print")
@role_required("student")
def print_student_qr():

    student = Student.query.filter_by(
        student_id=current_user.student_id
    ).first()

    if not student:
        return jsonify({"error": "Student not found."}), 404

    offices = get_office_status(student.student_id)
    overall_status = get_overall_status(offices)

    # Only generate the final clearance slip
    # when both offices are CLEARED.
    if overall_status != "CLEARED":
        return render_template(
            "qr_print.html",
            student=student,
            offices=offices,
            overall_status=overall_status,
            qr_data=None,
            printed_date=date.today().strftime("%B %d, %Y")
        )

    token = create_qr_token(student.student_id)
    qr_image = generate_qr_image(token)

    qr_data = (
        "data:image/png;base64,"
        + base64.b64encode(qr_image.getvalue()).decode("utf-8")
    )

    return render_template(
        "qr_print.html",
        student=student,
        offices=offices,
        overall_status=overall_status,
        qr_data=qr_data,
        printed_date=date.today().strftime("%B %d, %Y")
    )



# -----------------------------
# REGISTRAR PRINT CLEARANCE SLIP
# -----------------------------

@api_bp.get("/clearance/<student_id>/print")
@role_required("registrar_staff")
def print_clearance_slip(student_id):

    student = Student.query.filter_by(
        student_id=student_id
    ).first()

    if not student:
        return jsonify({
            "error": "Student not found."
        }), 404

    offices = get_office_status(student_id)

    if get_overall_status(offices) != "CLEARED":
        return jsonify({
            "error": "Cannot print. Both Library and Accounting must be cleared."
        }), 409

    return render_template(
        "clearance_slip.html",
        student=student,
        masked_id=mask_id(student.student_id),
        offices=offices,
        printed_date=date.today().strftime("%B %d, %Y")
    )
