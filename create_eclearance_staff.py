from getpass import getpass

from app import create_app
from database import db
from app.models import User
from werkzeug.security import generate_password_hash

app = create_app()

with app.app_context():
    username = input("Enter E-Clearance Staff username: ").strip()

    if not username:
        print("Username cannot be empty.")
    elif User.query.filter_by(username=username).first():
        print("That username already exists.")
    else:
        password = getpass("Enter password: ")
        confirm_password = getpass("Confirm password: ")

        if not password:
            print("Password cannot be empty.")
        elif password != confirm_password:
            print("Passwords do not match.")
        else:
            staff = User(
                username=username,
                password_hash=generate_password_hash(password),
                role="eclearance_staff",
                student_id=None
            )

            db.session.add(staff)
            db.session.commit()

            print("E-Clearance Staff account created successfully!")
