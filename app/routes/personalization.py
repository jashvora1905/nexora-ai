from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required, get_jwt_identity
from app.extensions import db
from app.models.user import User
from app.models.memory import Memory

personalization_bp = Blueprint('personalization', __name__)
def current_user(): return db.session.get(User, int(get_jwt_identity()))

@personalization_bp.get('')
@jwt_required()
def get_settings():
    user = current_user()
    return jsonify(settings={'memory_enabled': user.memory_enabled, 'custom_instructions': user.custom_instructions or '', 'response_style': user.response_style, 'preferred_language': user.preferred_language})

@personalization_bp.put('')
@jwt_required()
def update_settings():
    user = current_user(); data = request.get_json(silent=True) or {}
    if 'memory_enabled' in data: user.memory_enabled = bool(data['memory_enabled'])
    if 'custom_instructions' in data:
        value = str(data['custom_instructions']).strip()
        if len(value) > 2000: return jsonify(error='Custom instructions must be 2,000 characters or fewer.'), 400
        user.custom_instructions = value
    if 'response_style' in data:
        value = str(data['response_style'])
        if value not in {'concise','balanced','detailed'}: return jsonify(error='Invalid response style.'), 400
        user.response_style = value
    if 'preferred_language' in data:
        value = str(data['preferred_language']).strip()
        if not value or len(value) > 60: return jsonify(error='Enter a valid preferred language.'), 400
        user.preferred_language = value
    db.session.commit()
    return jsonify(message='Personalization settings saved.', settings={'memory_enabled': user.memory_enabled, 'custom_instructions': user.custom_instructions or '', 'response_style': user.response_style, 'preferred_language': user.preferred_language})

@personalization_bp.get('/memories')
@jwt_required()
def list_memories():
    user_id = int(get_jwt_identity())
    items = Memory.query.filter_by(user_id=user_id).order_by(Memory.updated_at.desc(), Memory.id.desc()).all()
    return jsonify(memories=[m.to_dict() for m in items])

@personalization_bp.post('/memories')
@jwt_required()
def create_memory():
    user_id = int(get_jwt_identity()); data = request.get_json(silent=True) or {}
    content = str(data.get('content','')).strip(); category = str(data.get('category','general')).strip().lower()
    if not content or len(content) > 500: return jsonify(error='Memory must contain 1–500 characters.'), 400
    if category not in {'general','identity','preferences','work','learning','goals'}: category = 'general'
    existing = Memory.query.filter_by(user_id=user_id, content=content).first()
    if existing: return jsonify(memory=existing.to_dict()), 200
    item = Memory(user_id=user_id, content=content, category=category, source='manual'); db.session.add(item); db.session.commit()
    return jsonify(memory=item.to_dict()), 201

@personalization_bp.delete('/memories/<int:memory_id>')
@jwt_required()
def delete_memory(memory_id):
    item = Memory.query.filter_by(id=memory_id, user_id=int(get_jwt_identity())).first()
    if not item: return jsonify(error='Memory not found.'), 404
    db.session.delete(item); db.session.commit(); return jsonify(message='Memory deleted.')
