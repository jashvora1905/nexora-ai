from flask import jsonify
from sqlalchemy.exc import SQLAlchemyError

def register_error_handlers(app):
    @app.errorhandler(404)
    def not_found(_): return jsonify(error='Resource not found.'), 404
    @app.errorhandler(413)
    def too_large(_): return jsonify(error='Request is too large.'), 413
    @app.errorhandler(SQLAlchemyError)
    def database_error(error):
        app.logger.exception('Database operation failed: %s', error)
        from app.extensions import db
        db.session.rollback()
        return jsonify(error='A database error occurred.'), 500
    @app.errorhandler(Exception)
    def unexpected_error(error):
        app.logger.exception('Unhandled application error: %s', error)
        return jsonify(error='An unexpected error occurred.'), 500
