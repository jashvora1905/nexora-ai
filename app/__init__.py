"""Nexora Flask application factory.

This module is the single entry point used by run.py and Flask-Migrate.
"""
from pathlib import Path

from flask import Flask, jsonify
from flask_jwt_extended import JWTManager
from flask_migrate import Migrate

from app.config import Config
from app.extensions import db

jwt = JWTManager()
migrate = Migrate()


def create_app(config_object=Config):
    """Create and configure a Nexora application instance."""
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_object)

    # Ensure local storage directories exist before routes receive uploads.
    Path(app.config["DOCUMENT_UPLOAD_DIR"]).mkdir(parents=True, exist_ok=True)
    Path(app.instance_path).mkdir(parents=True, exist_ok=True)

    db.init_app(app)
    jwt.init_app(app)
    migrate.init_app(app, db, compare_type=True)

    # Import every model so SQLAlchemy and Flask-Migrate see the full schema.
    from app import models  # noqa: F401

    # Register API blueprints.
    from app.routes.auth import auth_bp
    from app.routes.chat import chat_bp
    from app.routes.conversations import conversations_bp
    from app.routes.documents import documents_bp
    from app.routes.personalization import personalization_bp

    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(conversations_bp, url_prefix="/api/conversations")
    app.register_blueprint(chat_bp, url_prefix="/api/chat")
    app.register_blueprint(documents_bp, url_prefix="/api/documents")
    app.register_blueprint(personalization_bp, url_prefix="/api/personalization")

    # Serve the single-page application at the root URL.
    @app.get("/")
    def index():
        from flask import render_template
        return render_template("index.html")

    @app.get("/health")
    def health():
        return jsonify(status="ok", application="Nexora")

    @app.errorhandler(413)
    def request_too_large(_error):
        return jsonify(error="The uploaded file or request is too large."), 413

    return app
