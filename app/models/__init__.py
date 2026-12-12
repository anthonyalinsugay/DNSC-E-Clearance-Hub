from datetime import datetime, timezone, timedelta
from flask_login import UserMixin
from database import db


class User(UserMixin, db.Model):
    __tablename__ = "users"

    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(60), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False)
    student_id = db.Column(
        db.String(20),
        db.ForeignKey("students.student_id"),
        nullable=True
    )
    profile_picture = db.Column(db.String(255), nullable=True, default=None)
    must_change_password = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
        server_default=db.false()
    )


class Student(db.Model):
    __tablename__ = "students"

    student_id = db.Column(db.String(20), primary_key=True)
    full_name = db.Column(db.String(150), nullable=False)
    program = db.Column(db.String(100), nullable=False)
    year_level = db.Column(db.String(20), nullable=False)
    email = db.Column(db.String(150))
    registrar_status = db.Column(db.String(20), default="ENROLLED")


class ClearanceRecord(db.Model):
    __tablename__ = "clearance_records"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(
        db.String(20),
        db.ForeignKey("students.student_id"),
        nullable=False
    )
    office = db.Column(db.String(30), nullable=False)
    status = db.Column(db.String(20), nullable=False, default="HOLD")
    reason = db.Column(db.String(255))
    updated_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc)
    )

    __table_args__ = (
        db.UniqueConstraint(
            "student_id",
            "office",
            name="uq_student_office"
        ),
    )


class ImportReject(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    source_file = db.Column(db.String(255), nullable=False)
    row_number = db.Column(db.Integer)
    reason = db.Column(db.String(500), nullable=False)
    created_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc)
    )


class ProcessedManifest(db.Model):
    __tablename__ = "processed_manifests"

    id = db.Column(db.Integer, primary_key=True)
    nonce = db.Column(db.String(100), unique=True, nullable=False)
    filename = db.Column(db.String(255), nullable=False)


class ClearancePeriod(db.Model):
    __tablename__ = "clearance_periods"

    id = db.Column(db.Integer, primary_key=True)
    period_name = db.Column(db.String(100), nullable=False)
    start_date = db.Column(db.Date, nullable=False)
    working_days = db.Column(db.Integer, nullable=False)
    deadline = db.Column(db.Date, nullable=False)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    created_by_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=False
    )
    created_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc)
    )


class ActivityLog(db.Model):
    __tablename__ = "activity_logs"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        nullable=True
    )
    action = db.Column(db.String(100), nullable=False)
    description = db.Column(db.String(500), nullable=False)
    created_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    user = db.relationship("User", backref="activity_logs")

    @property
    def created_at_ph(self):
        if self.created_at is None:
            return None

        timestamp = self.created_at

        if timestamp.tzinfo is None:
            timestamp = timestamp.replace(tzinfo=timezone.utc)

        return timestamp.astimezone(timezone(timedelta(hours=8)))


class BookBorrowing(db.Model):
    __tablename__ = "book_borrowings"

    id = db.Column(db.Integer, primary_key=True)

    student_id = db.Column(
        db.String(20),
        db.ForeignKey("students.student_id"),
        nullable=False
    )

    book_title = db.Column(db.String(200), nullable=False)
    borrowed_date = db.Column(db.Date, nullable=False)
    due_date = db.Column(db.Date, nullable=False)
    returned_date = db.Column(db.Date, nullable=True)

    status = db.Column(
        db.String(20),
        nullable=False,
        default="BORROWED"
    )

    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    student = db.relationship("Student", backref="book_borrowings")


class LibraryFine(db.Model):
    __tablename__ = "library_fines"

    id = db.Column(db.Integer, primary_key=True)

    student_id = db.Column(
        db.String(20),
        db.ForeignKey("students.student_id"),
        nullable=False
    )

    amount = db.Column(db.Numeric(10, 2), nullable=False)
    reason = db.Column(db.String(255), nullable=False)

    status = db.Column(
        db.String(20),
        nullable=False,
        default="UNPAID"
    )

    created_at = db.Column(
        db.DateTime,
        nullable=False,
        default=lambda: datetime.now(timezone.utc)
    )

    paid_at = db.Column(db.DateTime, nullable=True)

    student = db.relationship("Student", backref="library_fines")


# ==========================================
# ACTIVITY LOGGER
# ==========================================

def record_activity(user_id, action, description):
    log = ActivityLog(
        user_id=user_id,
        action=action,
        description=description
    )

    db.session.add(log)
    db.session.commit()

    return log
