from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from sqlalchemy import desc
from app.extensions import db
from app.models.conversation import Conversation
from app.models.message import Message

conversations_bp = Blueprint('conversations', __name__)
def owner_id(): return int(get_jwt_identity())
def owned_conversation(conversation_id):
    return Conversation.query.filter_by(id=conversation_id, user_id=owner_id()).first()
@conversations_bp.get('')
@jwt_required()
def list_conversations():
    items = Conversation.query.filter_by(user_id=owner_id()).order_by(desc(Conversation.updated_at)).all()
    return jsonify(conversations=[c.to_dict() for c in items])
@conversations_bp.post('')
@jwt_required()
def create_conversation():
    data = request.get_json(silent=True) or {}; title = str(data.get('title','New chat')).strip()[:160] or 'New chat'
    c = Conversation(user_id=owner_id(), title=title); db.session.add(c); db.session.commit()
    return jsonify(conversation=c.to_dict(include_messages=True)), 201
@conversations_bp.get('/<int:conversation_id>')
@jwt_required()
def get_conversation(conversation_id):
    c = owned_conversation(conversation_id)
    if not c: return jsonify(error='Conversation not found.'), 404
    return jsonify(conversation=c.to_dict(include_messages=True))
@conversations_bp.patch('/<int:conversation_id>')
@jwt_required()
def rename_conversation(conversation_id):
    c = owned_conversation(conversation_id)
    if not c: return jsonify(error='Conversation not found.'), 404
    title = str((request.get_json(silent=True) or {}).get('title','')).strip()
    if not title or len(title) > 160: return jsonify(error='Title must contain 1–160 characters.'), 400
    c.title = title; db.session.commit(); return jsonify(conversation=c.to_dict())
@conversations_bp.delete('/<int:conversation_id>')
@jwt_required()
def delete_conversation(conversation_id):
    c = owned_conversation(conversation_id)
    if not c: return jsonify(error='Conversation not found.'), 404
    db.session.delete(c); db.session.commit(); return jsonify(message='Conversation deleted.')
@conversations_bp.post('/<int:conversation_id>/messages')
@jwt_required()
def add_message(conversation_id):
    c = owned_conversation(conversation_id)
    if not c: return jsonify(error='Conversation not found.'), 404
    data = request.get_json(silent=True) or {}; role = data.get('role'); content = str(data.get('content','')).strip()
    if role not in ('user','assistant') or not content: return jsonify(error='A valid role and non-empty content are required.'), 400
    if len(content) > 50000: return jsonify(error='Message exceeds the 50,000 character limit.'), 413
    m = Message(conversation_id=c.id, role=role, content=content); db.session.add(m)
    if role == 'user' and c.title == 'New chat': c.title = content[:60] + ('…' if len(content) > 60 else '')
    db.session.commit(); return jsonify(message=m.to_dict()), 201
