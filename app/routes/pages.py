import os
import uuid
import requests

import csv
import io
import re
from types import SimpleNamespace
from flask import make_response

from flask import (
    Blueprint, render_template, abort,
    request, redirect, url_for, flash, current_app,
    jsonify
)

from flask_login import login_required, current_user
from werkzeug.utils import secure_filename

from app.models import (User, Student, ClearanceRecord, ClearancePeriod, ActivityLog, BookBorrowing, LibraryFine, record_activity)

from app.services import calculate_working_day_deadline
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from database import db

from app.services import get_public_holidays
import calendar


pages_bp = Blueprint("pages", __name__)

ALLOWED_EXTENSIONS = {"jpg", "jpeg", "png"}


def allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


@pages_bp.route("/")
def home():
    return render_template("home.html")


# -----------------------------
# DASHBOARD
# -----------------------------

@pages_bp.route("/dashboard")
@login_required
def dashboard():

    role = current_user.role

    # STUDENT DASHBOARD
    if role == "student":

        active_period = ClearancePeriod.query.filter_by(
            is_active=True
        ).first()

        days_remaining = None

        if active_period and active_period.deadline:
            days_remaining = (
                active_period.deadline - date.today()
            ).days

        return render_template(
            "student_dashboard.html",
            role=role,
            active_period=active_period,
            days_remaining=days_remaining
        )

    # LIBRARY STAFF DASHBOARD

    elif role == "library_staff":

        return render_template(
            "library_dashboard.html",
            role=role
        )
    

    # ACCOUNTING STAFF DASHBOARD

    elif role == "accounting_staff":

        return render_template(
            "accounting_dashboard.html",
            role=role
        )
    

    # REGISTRAR STAFF DASHBOARD
    
    elif role == "registrar_staff":
        return render_template(
            "registrar_dashboard.html",
            role=role
        )

    
    # E-CLEARANCE STAFF DASHBOARD

    elif role == "eclearance_staff":

        # Total registered students
        total_students = Student.query.count()

        # Get the active clearance period
        active_period = ClearancePeriod.query.filter_by(
            is_active=True
        ).first()

        # Check Hub API status
        try:
            response = current_app.test_client().get("/api/health")
            hub_status = (
                "Online" if response.status_code == 200
                else "Unavailable"
            )
        except Exception:
            hub_status = "Unavailable"

        # Get the five most recent activities
        recent_activities = ActivityLog.query.order_by(
            ActivityLog.created_at.desc()
        ).limit(5).all()

        return render_template(
            "eclearance_dashboard.html",
            role=role,
            total_students=total_students,
            active_period=active_period,
            hub_status=hub_status,
            recent_activities=recent_activities
        )

    else:
        abort(403)


# -----------------------------
# VERIFY STUDENT PAGE
# E-CLEARANCE STAFF ONLY
# -----------------------------

@pages_bp.route("/eclearance/verify-student")
@login_required
def verify_student():

    if current_user.role != "eclearance_staff":
        abort(403)

    return render_template("eclearance_verify_student.html")


# -----------------------------
# CLEARANCE PERIOD MANAGEMENT
# E-CLEARANCE STAFF ONLY
# -----------------------------

@pages_bp.route("/eclearance/period", methods=["GET", "POST"])
@login_required
def clearance_period():

    if current_user.role != "eclearance_staff":
        abort(403)

    if request.method == "POST":

        period_name = request.form.get("period_name", "").strip()
        start_date_text = request.form.get("start_date", "").strip()
        working_days_text = request.form.get("working_days", "").strip()

        try:
            if not period_name:
                raise ValueError("Period name is required.")

            start_date = date.fromisoformat(start_date_text)
            working_days = int(working_days_text)

            if not 1 <= working_days <= 365:
                raise ValueError("Working days must be between 1 and 365.")

            deadline = calculate_working_day_deadline(
                start_date,
                working_days
            )

            # Deactivate the previous active period.
            ClearancePeriod.query.filter_by(
                is_active=True
            ).update({"is_active": False})

            # Save the new active period.
            new_period = ClearancePeriod(
                period_name=period_name,
                start_date=start_date,
                working_days=working_days,
                deadline=deadline,
                is_active=True,
                created_by_id=current_user.id
            )

            db.session.add(new_period)
            db.session.commit()

            # Record the activity after successful creation.
            record_activity(
                current_user.id,
                "CREATE_CLEARANCE_PERIOD",
                f"Created clearance period: {period_name}"
            )

            flash("Clearance period published successfully!", "success")
            return redirect(url_for("pages.clearance_period"))

        except (ValueError, RuntimeError) as exc:
            db.session.rollback()
            flash(str(exc), "error")

    active_period = ClearancePeriod.query.filter_by(
        is_active=True
    ).first()

    return render_template(
        "eclearance_period.html",
        active_period=active_period
    )



# -----------------------------
# E-CLEARANCE CALENDAR
# -----------------------------

@pages_bp.route("/eclearance/calendar")
@login_required
def eclearance_calendar():

    if current_user.role != "eclearance_staff":
        abort(403)

    today = date.today()

    try:
        year = int(request.args.get("year", today.year))
        month = int(request.args.get("month", today.month))

        if not 1 <= month <= 12 or not 2000 <= year <= 2100:
            raise ValueError("Invalid calendar date.")

        holidays = get_public_holidays(year)

    except (ValueError, RuntimeError) as exc:
        flash(str(exc), "error")
        year, month = today.year, today.month
        holidays = []

    periods = ClearancePeriod.query.order_by(
        ClearancePeriod.start_date.desc()
    ).all()

    month_calendar = calendar.monthcalendar(year, month)

    return render_template(
        "eclearance_calendar.html",
        year=year,
        month=month,
        month_name=calendar.month_name[month],
        month_calendar=month_calendar,
        holidays=holidays,
        periods=periods,
        today=today
    )


# -----------------------------
# API MONITORING
# E-CLEARANCE STAFF ONLY
# -----------------------------

@pages_bp.route("/eclearance/api-monitoring")
@login_required
def eclearance_api_monitoring():

    if current_user.role != "eclearance_staff":
        abort(403)

    # ---------------------------------
    # 1. CHECK OVERALL API HEALTH
    # ---------------------------------

    health_checks = []

    # Check E-Clearance Hub API
    try:
        with current_app.test_client() as client:
            hub_response = client.get("/api/health")

        health_checks.append({
            "name": "E-Clearance Hub API",
            "status_code": hub_response.status_code,
            "status": (
                "Online" if hub_response.status_code == 200
                else "Unavailable"
            )
        })

    except Exception:
        health_checks.append({
            "name": "E-Clearance Hub API",
            "status_code": None,
            "status": "Unavailable"
        })

    # Check Registrar Mock API
    registrar_url = (
        current_app.config["REGISTRAR_BASE_URL"].rstrip("/") + "/health"
    )

    try:
        response = requests.get(registrar_url, timeout=2)

        health_checks.append({
            "name": "Registrar API",
            "status_code": response.status_code,
            "status": (
                "Online" if response.status_code == 200
                else "Unavailable"
            )
        })

    except requests.RequestException:
        health_checks.append({
            "name": "Registrar API",
            "status_code": None,
            "status": "Unavailable"
        })

        # Check Nager.Date using the local holiday cache first.
        year = date.today().year
        country = current_app.config.get("NAGER_COUNTRY", "PH")

        project_folder = os.path.dirname(current_app.root_path)
        cache_file = os.path.join(
            project_folder,
            "data",
            "holidays",
            f"{country}_{year}.json"
        )

        if os.path.isfile(cache_file):
            health_checks.append({
                "name": "Nager.Date Public Holidays",
                "status_code": None,
                "status": "Local Cache Available",
                "details": f"Saved holiday data for {year} is available offline."
            })

        else:
            holidays_url = (
                f"https://date.nager.at/api/v3/"
                f"PublicHolidays/{year}/{country}"
            )

            try:
                response = requests.get(holidays_url, timeout=2)

                health_checks.append({
                    "name": "Nager.Date Public Holidays",
                    "status_code": response.status_code,
                    "status": (
                        "Online" if response.status_code == 200
                        else "Unavailable"
                    ),
                    "details": "Holiday data will be downloaded when available."
                })

            except requests.RequestException:
                health_checks.append({
                    "name": "Nager.Date Public Holidays",
                    "status_code": None,
                    "status": "Unavailable",
                    "details": "No local holiday cache or internet connection."
                })

    # ---------------------------------
    # 2. CHECK API ENDPOINT ACCESS
    # ---------------------------------

    api_routes = []

    # GET endpoints that should not be automatically called
    # because they may perform actions or require special input.
    excluded_paths = {
        "/api/qr/generate",
        "/api/qr/print"
    }

    with current_app.test_client() as client:

        # Use the currently logged-in E-Clearance Staff account
        with client.session_transaction() as session:
            session["_user_id"] = str(current_user.get_id())
            session["_fresh"] = True

        for rule in current_app.url_map.iter_rules():

            if not rule.endpoint.startswith("api."):
                continue

            methods = sorted(
                method for method in rule.methods
                if method not in {"HEAD", "OPTIONS"}
            )

            for method in methods:

                status_code = None
                status_label = "Not Tested"

                # ---------------------------------
                # POST ENDPOINTS
                # ---------------------------------

                if method == "POST":
                    status_label = "Manual Test Required"

                # ---------------------------------
                # GET ENDPOINTS WITH PARAMETERS
                # ---------------------------------

                elif "<" in rule.rule:
                    status_label = "Requires Parameters"

                # ---------------------------------
                # EXCLUDED GET ENDPOINTS
                # ---------------------------------

                elif rule.rule in excluded_paths:
                    status_label = "Manual Test Required"

                # ---------------------------------
                # AUTOMATIC GET TEST
                # ---------------------------------

                elif method == "GET":

                    try:
                        result = client.get(rule.rule)
                        status_code = result.status_code

                        if 200 <= status_code < 300:
                            status_label = "Operational"

                        elif status_code in (401, 403):
                            status_label = "Access Restricted"

                        elif status_code == 404:
                            status_label = "Not Found"

                        elif status_code >= 500:
                            status_label = "Server Error"

                        else:
                            status_label = "Client Error"

                    except Exception:
                        status_label = "Check Failed"

                api_routes.append({
                    "endpoint": rule.rule,
                    "method": method,
                    "status_code": status_code,
                    "status_label": status_label
                })

    # Sort endpoints alphabetically
    api_routes.sort(
        key=lambda item: (item["endpoint"], item["method"])
    )

    # ---------------------------------
    # 3. DISPLAY MONITORING PAGE
    # ---------------------------------

    return render_template(
        "eclearance_api_monitoring.html",
        api_routes=api_routes,
        health_checks=health_checks
    )



# -----------------------------
# STUDENT PROFILE PICTURE UPLOAD
# -----------------------------

@pages_bp.route("/profile/upload", methods=["POST"])
@login_required
def upload_profile_picture():

    if current_user.role != "student":
        abort(403)

    file = request.files.get("profile_picture")

    if not file or file.filename == "":
        flash("Please select a picture first.", "error")
        return redirect(url_for("pages.dashboard"))

    if not allowed_file(file.filename):
        flash("Only JPG, JPEG, and PNG images are allowed.", "error")
        return redirect(url_for("pages.dashboard"))

    # Check actual image content, not just the filename.
    try:
        from PIL import Image

        image = Image.open(file.stream)
        image.verify()

        if image.format not in {"JPEG", "PNG"}:
            raise ValueError("Unsupported image format.")

        file.stream.seek(0)

    except Exception:
        flash("The selected file is not a valid JPG or PNG image.", "error")
        return redirect(url_for("pages.dashboard"))

    # Generate a unique filename.
    extension = file.filename.rsplit(".", 1)[1].lower()

    filename = secure_filename(
        f"user_{current_user.id}_{uuid.uuid4().hex}.{extension}"
    )

    upload_folder = current_app.config["UPLOAD_FOLDER"]
    os.makedirs(upload_folder, exist_ok=True)

    # Save the new picture.
    file.save(os.path.join(upload_folder, filename))

    # Delete the previous picture, if one exists.
    old_filename = current_user.profile_picture

    current_user.profile_picture = filename
    db.session.commit()

    if old_filename:
        old_path = os.path.join(upload_folder, old_filename)

        if os.path.isfile(old_path):
            os.remove(old_path)

    flash("Profile picture updated successfully!", "success")

    return redirect(url_for("pages.dashboard"))


# -----------------------------
# ACTIVITY LOGS
# E-CLEARANCE STAFF ONLY
# -----------------------------

@pages_bp.route("/eclearance/activity-logs")
@login_required
def eclearance_activity_logs():

    if current_user.role != "eclearance_staff":
        abort(403)

    activities = ActivityLog.query.order_by(
        ActivityLog.created_at.desc()
    ).all()

    return render_template(
        "eclearance_activity_logs.html",
        activities=activities
    )


# -----------------------------
# E-CLEARANCE REPORTS
# E-CLEARANCE STAFF ONLY
# -----------------------------

@pages_bp.route("/eclearance/reports")
@login_required
def eclearance_reports():

    if current_user.role != "eclearance_staff":
        abort(403)

    students = Student.query.order_by(Student.full_name.asc()).all()

    total_students = len(students)
    fully_cleared = 0
    pending_students = 0

    report_data = []

    for student in students:

        records = ClearanceRecord.query.filter_by(
            student_id=student.student_id
        ).all()

        library = next(
            (r for r in records if r.office.lower() == "library"),
            None
        )

        accounting = next(
            (r for r in records if r.office.lower() == "accounting"),
            None
        )

        library_status = library.status if library else "PENDING"
        accounting_status = accounting.status if accounting else "PENDING"

        is_fully_cleared = (
            library_status.upper() == "CLEARED"
            and accounting_status.upper() == "CLEARED"
        )

        if is_fully_cleared:
            fully_cleared += 1
        else:
            pending_students += 1

        report_data.append({
            "student_id": student.student_id,
            "full_name": student.full_name,
            "program": student.program,
            "year_level": student.year_level,
            "library_status": library_status,
            "accounting_status": accounting_status,
            "overall_status": "FULLY CLEARED" if is_fully_cleared else "PENDING"
        })

    return render_template(
        "eclearance_reports.html",
        total_students=total_students,
        fully_cleared=fully_cleared,
        pending_students=pending_students,
        report_data=report_data
    )


# -----------------------------
# DOWNLOAD CLEARANCE REPORT CSV
# E-CLEARANCE STAFF ONLY
# -----------------------------

@pages_bp.route("/eclearance/reports/download")
@login_required
def download_clearance_report():

    if current_user.role != "eclearance_staff":
        abort(403)

    students = Student.query.order_by(
        Student.full_name.asc()
    ).all()

    output = io.StringIO()
    writer = csv.writer(output)

    # CSV HEADERS
    writer.writerow([
        "Student ID",
        "Student Name",
        "Program",
        "Year Level",
        "Library Status",
        "Accounting Status",
        "Overall Status"
    ])

    # STUDENT RECORDS
    for student in students:

        records = ClearanceRecord.query.filter_by(
            student_id=student.student_id
        ).all()

        library = next(
            (r for r in records if (r.office or "").lower() == "library"),
            None
        )

        accounting = next(
            (r for r in records if (r.office or "").lower() == "accounting"),
            None
        )

        library_status = library.status if library else "PENDING"
        accounting_status = accounting.status if accounting else "PENDING"

        fully_cleared = (
            library_status.upper() == "CLEARED"
            and accounting_status.upper() == "CLEARED"
        )

        overall_status = (
            "FULLY CLEARED" if fully_cleared else "PENDING"
        )

        writer.writerow([
            student.student_id,
            student.full_name,
            student.program,
            student.year_level,
            library_status,
            accounting_status,
            overall_status
        ])

    response = make_response("\ufeff" + output.getvalue())
    response.headers["Content-Disposition"] = (
        "attachment; filename=DNSC_Clearance_Report.csv"
    )
    response.headers["Content-Type"] = (
        "text/csv; charset=utf-8"
    )

    return response


# -----------------------------
# DOWNLOAD CLEARANCE REPORT JSON
# E-CLEARANCE STAFF ONLY
# -----------------------------

@pages_bp.route("/eclearance/reports/download-json")
@login_required
def download_clearance_report_json():

    if current_user.role != "eclearance_staff":
        abort(403)

    students = Student.query.order_by(
        Student.full_name.asc()
    ).all()

    report_data = []

    for student in students:

        records = ClearanceRecord.query.filter_by(
            student_id=student.student_id
        ).all()

        library = next(
            (r for r in records if (r.office or "").lower() == "library"),
            None
        )

        accounting = next(
            (r for r in records if (r.office or "").lower() == "accounting"),
            None
        )

        library_status = library.status if library else "PENDING"
        accounting_status = accounting.status if accounting else "PENDING"

        fully_cleared = (
            library_status.upper() == "CLEARED"
            and accounting_status.upper() == "CLEARED"
        )

        report_data.append({
            "student_id": student.student_id,
            "full_name": student.full_name,
            "program": student.program,
            "year_level": student.year_level,
            "library_status": library_status,
            "accounting_status": accounting_status,
            "overall_status": (
                "FULLY CLEARED" if fully_cleared else "PENDING"
            )
        })

    response = make_response(
        jsonify(report_data)
    )

    response.headers["Content-Disposition"] = (
        "attachment; filename=DNSC_Clearance_Report.json"
    )
    response.headers["Content-Type"] = "application/json"

    return response



# ==========================================
# LIBRARY BORROWED BOOKS AND FINES
# LIBRARY STAFF ONLY
# ==========================================

# AUTOMATIC LIBRARY CLEARANCE STATUS
def sync_library_clearance(student_id):
    """Synchronize Library Clearance with tracked books and fines."""

    borrowed_count = BookBorrowing.query.filter_by(
        student_id=student_id,
        status="BORROWED"
    ).count()

    unpaid_count = LibraryFine.query.filter_by(
        student_id=student_id,
        status="UNPAID"
    ).count()

    clearance = ClearanceRecord.query.filter_by(
        student_id=student_id,
        office="library"
    ).first()

    if clearance is None:
        clearance = ClearanceRecord(
            student_id=student_id,
            office="library",
            status="CLEARED"
        )
        db.session.add(clearance)

    if borrowed_count > 0 or unpaid_count > 0:
        clearance.status = "HOLD"

    elif not (clearance.reason or "").strip():
        clearance.status = "CLEARED"


# LIBRARY BORROWING PAGE
@pages_bp.route("/library/borrowing", methods=["GET", "POST"])
@login_required
def library_borrowing():

    if current_user.role != "library_staff":
        abort(403)

    if request.method == "POST":

        action = request.form.get("action", "").strip()
        student_id = request.form.get("student_id", "").strip()

        student = Student.query.filter_by(
            student_id=student_id
        ).first()

        try:

            if not student:
                raise ValueError("Please select a valid student.")

            # ==========================================
            # 1. RECORD A BORROWED BOOK
            # ==========================================
            if action == "add_book":

                book_title = request.form.get(
                    "book_title", ""
                ).strip()

                borrowed_date = date.fromisoformat(
                    request.form.get("borrowed_date", "")
                )

                due_date = date.fromisoformat(
                    request.form.get("due_date", "")
                )

                if not book_title:
                    raise ValueError("Book title is required.")

                if due_date < borrowed_date:
                    raise ValueError(
                        "Due date cannot be earlier than borrowed date."
                    )

                borrowing = BookBorrowing(
                    student_id=student.student_id,
                    book_title=book_title,
                    borrowed_date=borrowed_date,
                    due_date=due_date,
                    status="BORROWED"
                )

                db.session.add(borrowing)

                # UPDATE LIBRARY CLEARANCE
                sync_library_clearance(student.student_id)

                db.session.commit()

                flash(
                    "Borrowed book recorded successfully.",
                    "success"
                )

            # ==========================================
            # 2. MARK BOOK AS RETURNED
            # ==========================================
            elif action == "return_book":

                borrowing_id = request.form.get("borrowing_id")

                borrowing = BookBorrowing.query.filter_by(
                    id=borrowing_id,
                    student_id=student.student_id
                ).first()

                if not borrowing:
                    raise ValueError("Borrowing record not found.")

                if borrowing.status != "BORROWED":
                    raise ValueError("This book is already returned.")

                borrowing.status = "RETURNED"
                borrowing.returned_date = date.today()

                # UPDATE LIBRARY CLEARANCE
                sync_library_clearance(student.student_id)

                db.session.commit()

                flash(
                    "Book marked as returned.",
                    "success"
                )

            # ==========================================
            # 3. RECORD A FINE
            # ==========================================
            elif action == "add_fine":

                amount_text = request.form.get(
                    "amount", ""
                ).strip()

                reason = request.form.get(
                    "fine_reason", ""
                ).strip()

                try:
                    amount = Decimal(amount_text)
                except (InvalidOperation, ValueError):
                    raise ValueError("Enter a valid fine amount.")

                if amount <= 0:
                    raise ValueError(
                        "Fine amount must be greater than zero."
                    )

                if not reason:
                    raise ValueError("Fine reason is required.")

                fine = LibraryFine(
                    student_id=student.student_id,
                    amount=amount,
                    reason=reason,
                    status="UNPAID"
                )

                db.session.add(fine)

                # UPDATE LIBRARY CLEARANCE
                sync_library_clearance(student.student_id)

                db.session.commit()

                flash(
                    "Fine recorded successfully.",
                    "success"
                )

            # ==========================================
            # 4. MARK FINE AS PAID
            # ==========================================
            elif action == "pay_fine":

                fine_id = request.form.get("fine_id")

                fine = LibraryFine.query.filter_by(
                    id=fine_id,
                    student_id=student.student_id
                ).first()

                if not fine:
                    raise ValueError("Fine record not found.")

                if fine.status != "UNPAID":
                    raise ValueError("This fine is already paid.")

                fine.status = "PAID"
                fine.paid_at = datetime.now(timezone.utc)

                # UPDATE LIBRARY CLEARANCE
                sync_library_clearance(student.student_id)

                db.session.commit()

                flash(
                    "Fine marked as paid.",
                    "success"
                )

            else:
                raise ValueError("Invalid action.")

        except (ValueError, TypeError, InvalidOperation) as exc:
            db.session.rollback()
            flash(str(exc), "error")

        except Exception:
            db.session.rollback()

            current_app.logger.exception(
                "Library borrowing/fines operation failed."
            )

            flash(
                "An unexpected error occurred. Please try again.",
                "error"
            )

        return redirect(url_for("pages.library_borrowing"))

    
    # ==========================================
    # LOAD LIBRARY RECORDS
    # ==========================================

    students = Student.query.order_by(
        Student.full_name.asc()
    ).all()

    # MANUALLY RECORDED BOOKS
    borrowings = BookBorrowing.query.order_by(
        BookBorrowing.created_at.desc()
    ).all()

    # MANUALLY RECORDED FINES
    fines = LibraryFine.query.order_by(
        LibraryFine.created_at.desc()
    ).all()

    # IMPORTED LIBRARY RECORDS
    imported_borrowings = []
    imported_fines = []

    imported_borrowed_count = 0
    imported_fine_count = 0
    imported_fine_balance = Decimal("0.00")

    library_records = ClearanceRecord.query.filter_by(
        office="library"
    ).all()

    for clearance in library_records:

        reason = clearance.reason or ""

        # Read imported unreturned book count
        books_match = re.search(
            r"unreturned\s+books\s*:\s*(\d+)",
            reason,
            re.IGNORECASE
        )

        # Read imported unpaid fine amount
        fines_match = re.search(
            r"unpaid\s+fines\s*:\s*([0-9]+(?:\.[0-9]+)?)",
            reason,
            re.IGNORECASE
        )

        book_count = int(books_match.group(1)) if books_match else 0

        fine_amount = (
            Decimal(fines_match.group(1))
            if fines_match else Decimal("0.00")
        )

        student = db.session.get(
            Student,
            clearance.student_id
        )

        if not student:
            continue

        # Add imported unreturned books
        for _ in range(book_count):

            imported_borrowings.append(
                SimpleNamespace(
                    id=None,
                    student_id=student.student_id,
                    student=student,
                    book_title="",
                    borrowed_date=None,
                    due_date=None,
                    status="BORROWED"
                )
            )

        imported_borrowed_count += book_count

        # Add imported unpaid fine
        if fine_amount > 0:

            imported_fines.append(
                SimpleNamespace(
                    id=None,
                    student_id=student.student_id,
                    student=student,
                    reason="",
                    amount=fine_amount,
                    status="UNPAID"
                )
            )

            imported_fine_count += 1
            imported_fine_balance += fine_amount

    # COMBINE IMPORTED AND MANUAL RECORDS
    all_borrowings = imported_borrowings + borrowings
    all_fines = imported_fines + fines

    # SUMMARY COUNTS
    total_borrowed = (
        imported_borrowed_count
        + BookBorrowing.query.filter_by(status="BORROWED").count()
    )

    total_returned = BookBorrowing.query.filter_by(
        status="RETURNED"
    ).count()

    unpaid_fines = LibraryFine.query.filter_by(
        status="UNPAID"
    ).all()

    unpaid_count = imported_fine_count + len(unpaid_fines)

    unpaid_balance = imported_fine_balance + sum(
        (
            Decimal(str(fine.amount))
            for fine in unpaid_fines
        ),
        Decimal("0.00")
    )

    return render_template(
        "library_borrowing.html",
        students=students,
        borrowings=all_borrowings,
        fines=all_fines,
        total_borrowed=total_borrowed,
        total_returned=total_returned,
        unpaid_count=unpaid_count,
        unpaid_balance=unpaid_balance
    )


