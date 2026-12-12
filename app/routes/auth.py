from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_user, logout_user, login_required, current_user
from werkzeug.security import generate_password_hash, check_password_hash
from app.models import User, Student, record_activity
from database import db
from sqlalchemy import func
from flask import jsonify


auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login", methods=["GET", "POST"])
def login():

    # If someone opens /login directly, send them to the landing page.
    if request.method == "GET":
        return redirect(url_for("pages.home"))

    username = request.form.get("username", "").strip()
    password = request.form.get("password", "")

    # Check username first.
    user = User.query.filter_by(username=username).first()

    # If no username matches, check student email.
    if not user:
        user = (
            User.query
            .join(Student, User.student_id == Student.student_id)
            .filter(
                User.role == "student",
                func.lower(Student.email) == username.lower()
            )
            .first()
        )

    if user and check_password_hash(user.password_hash, password):
        login_user(user)

        record_activity(
            user.id,
            "LOGIN",
            f"{user.username} logged in successfully."
        )

        return redirect(url_for("pages.dashboard"))

    flash("Invalid username/email or password.", "error")

    return redirect(url_for("pages.home"))



@auth_bp.route("/change-password", methods=["GET", "POST"])
@login_required
def change_password():
    user = current_user

    if user.role != "student":
        flash("This page is only available to student accounts.", "error")
        return redirect(url_for("pages.dashboard"))

    if request.method == "POST":
        current_password = request.form.get("current_password", "")
        new_password = request.form.get("new_password", "")
        confirm_password = request.form.get("confirm_password", "")

        is_ajax = request.headers.get("X-Requested-With") == "XMLHttpRequest"

        error_message = None

        if not check_password_hash(user.password_hash, current_password):
            error_message = "Current password is incorrect."

        elif len(new_password) < 8:
            error_message = "Password must contain at least 8 characters."

        elif not any(c.isupper() for c in new_password):
            error_message = "Password must contain an uppercase letter."

        elif not any(c.islower() for c in new_password):
            error_message = "Password must contain a lowercase letter."

        elif not any(c.isdigit() for c in new_password):
            error_message = "Password must contain a number."

        elif not any(not c.isalnum() for c in new_password):
            error_message = "Password must contain a special character."

        elif new_password != confirm_password:
            error_message = "Password confirmation does not match."

        elif check_password_hash(user.password_hash, new_password):
            error_message = "Your new password must be different from your current password."

        if error_message:
            if is_ajax:
                return jsonify({
                    "success": False,
                    "message": error_message
                }), 400

            flash(error_message, "error")
            return render_template("change_password.html")

        user.password_hash = generate_password_hash(
            new_password,
            method="pbkdf2:sha256"
        )
        user.must_change_password = False

        db.session.commit()

        record_activity(
            user.id,
            "CHANGE_PASSWORD",
            "Student successfully changed their password."
        )

        if is_ajax:
            return jsonify({
                "success": True,
                "message": "Password changed successfully!",
                "redirect": url_for("pages.dashboard")
            })

        flash("Password changed successfully!", "success")
        return redirect(url_for("pages.dashboard"))

    return render_template("change_password.html")



@auth_bp.route("/logout")
@login_required
def logout():

    user_id = current_user.id
    username = current_user.username

    record_activity(
        user_id,
        "LOGOUT",
        f"{username} logged out."
    )

    logout_user()

    flash("You have been logged out successfully.", "success")

    return redirect(url_for("pages.home"))


# Public self-registration creates STUDENT accounts only.
# Staff accounts must be provisioned locally by the project owner.
@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        student_id = request.form.get("student_id", "").strip()

        if not username or len(password) < 8 or not student_id:
            flash("Enter all fields. Password must be at least 8 characters.", "error")

        elif User.query.filter_by(username=username).first():
            flash("Username already exists.", "error")

        elif not Student.query.filter_by(student_id=student_id).first():
            flash("Student ID is not in the Registrar masterlist. Sync students first.", "error")

        else:
            db.session.add(
                User(
                    username=username,
                    password_hash=generate_password_hash(
                        password,
                        method="pbkdf2:sha256"
                    ),
                    role="student",
                    student_id=student_id
                )
            )

            db.session.commit()

            flash("Account created. You can now log in.", "success")
            return redirect(url_for("auth.login"))

    return render_template("register.html")
