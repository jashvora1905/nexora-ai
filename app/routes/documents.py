"""Authenticated personal knowledge-base document endpoints."""
import os
import uuid
from pathlib import Path
from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required
from werkzeug.utils import secure_filename
from app.extensions import db
from app.models.document import Document
from app.services.document_service import SUPPORTED_EXTENSIONS, ingest_document

documents_bp = Blueprint('documents', __name__)


def _user_id(): return int(get_jwt_identity())


def _upload_dir(user_id):
    root = Path(current_app.config['DOCUMENT_UPLOAD_DIR']) / str(user_id)
    root.mkdir(parents=True, exist_ok=True)
    return root


@documents_bp.get('')
@jwt_required()
def list_documents():
    docs = Document.query.filter_by(user_id=_user_id()).order_by(Document.created_at.desc()).all()
    return jsonify(documents=[d.to_dict() for d in docs])


@documents_bp.post('')
@jwt_required()
def upload_document():
    file = request.files.get('file')
    if not file or not file.filename: return jsonify(error='Choose a file to upload.'), 400
    filename = secure_filename(file.filename)
    extension = filename.rsplit('.', 1)[-1].lower() if '.' in filename else ''
    if extension not in SUPPORTED_EXTENSIONS:
        return jsonify(error='Unsupported file type. Upload PDF, DOCX, PPTX, XLSX, CSV, TXT or MD.'), 415
    user_id = _user_id()
    stored_name = uuid.uuid4().hex + '.' + extension
    path = _upload_dir(user_id) / stored_name
    max_bytes = current_app.config['DOCUMENT_MAX_BYTES']
    try:
        file.save(path)
        size = path.stat().st_size
        if size == 0: raise ValueError('The uploaded file is empty.')
        if size > max_bytes: raise ValueError(f'File exceeds the {max_bytes // (1024 * 1024)} MB limit.')
        doc = Document(user_id=user_id, filename=filename[:255], stored_name=stored_name,
                       file_type=extension, size_bytes=size, status='processing')
        db.session.add(doc); db.session.commit()
        count = ingest_document(doc, path)
        return jsonify(document=doc.to_dict(), message=f'Indexed {count} text chunks.'), 201
    except Exception as exc:
        db.session.rollback()
        try: path.unlink(missing_ok=True)
        except OSError: pass
        if isinstance(exc, ValueError): return jsonify(error=str(exc)), 422
        current_app.logger.exception('Document ingestion failed')
        return jsonify(error='Could not read or index this document. Check that the file is valid.'), 422


@documents_bp.delete('/<int:document_id>')
@jwt_required()
def delete_document(document_id):
    doc = Document.query.filter_by(id=document_id, user_id=_user_id()).first()
    if not doc: return jsonify(error='Document not found.'), 404
    path = Path(current_app.config['DOCUMENT_UPLOAD_DIR']) / str(_user_id()) / doc.stored_name
    db.session.delete(doc); db.session.commit()
    try: path.unlink(missing_ok=True)
    except OSError: current_app.logger.warning('Could not remove document file %s', path)
    return jsonify(message='Document and indexed content deleted.')
