import os

from flask import Flask
from flask_login import LoginManager

from config import Config
from database import db

login_manager = LoginManager()
login_manager.login_view = "auth.login"


def create_app(test_config=None):
    app = Flask(__name__)

    app.config.from_object(Config)

    if test_config:
        app.config.update(test_config)

    app.config["UPLOAD_FOLDER"] = os.path.join(
        app.root_path,
        "static",
        "uploads",
        "profile_pictures"
    )

    app.config["MAX_CONTENT_LENGTH"] = 2 * 1024 * 1024

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    db.init_app(app)
    login_manager.init_app(app)

    from app.models import (
        User,
        Student,
        ClearanceRecord,
        ImportReject,
        ProcessedManifest,
        ClearancePeriod,
        ActivityLog,
        BookBorrowing,
        LibraryFine
    )

    from app.routes.auth import auth_bp
    from app.routes.pages import pages_bp
    from app.routes.api import api_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(pages_bp)
    app.register_blueprint(api_bp, url_prefix="/api")

    @login_manager.user_loader
    def load_user(user_id):
        return db.session.get(User, int(user_id))

    with app.app_context():
        db.create_all()

    return app
