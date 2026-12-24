from flask import Flask, jsonify, render_template
from flask_jwt_extended import JWTManager
from flask_migrate import Migrate
from app.config import Config
from app.extensions import db
from app.routes.auth import auth_bp
from app.routes.conversations import conversations_bp
from app.routes.chat import chat_bp
from app.routes.personalization import personalization_bp
from app.utils.errors import register_error_handlers

def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    db.init_app(app)
    JWTManager(app)
    Migrate(app, db)
    from app import models  # noqa: F401
    app.register_blueprint(auth_bp, url_prefix='/api/auth')
    app.register_blueprint(conversations_bp, url_prefix='/api/conversations')
    app.register_blueprint(chat_bp, url_prefix='/api/chat')
    app.register_blueprint(personalization_bp, url_prefix='/api/personalization')
    register_error_handlers(app)
    @app.get('/')
    def index():
        return render_template('index.html')
    @app.get('/health')
    def health():
        return jsonify(status='ok', service='Nexora')
    return app
