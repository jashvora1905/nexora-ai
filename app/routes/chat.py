"""Streaming chat endpoints."""
import json
from flask import Blueprint, Response, current_app, jsonify, request, stream_with_context
from flask_jwt_extended import get_jwt_identity, jwt_required
from app.extensions import db
from app.models.conversation import Conversation
from app.models.message import Message
from app.models.user import User
from app.models.memory import Memory
from app.services.llm_service import LLMError, list_models, stream_chat

chat_bp = Blueprint('chat', __name__)


def _owned(conversation_id):
    return Conversation.query.filter_by(id=conversation_id, user_id=int(get_jwt_identity())).first()


def _history(conversation, omit_message_id=None):
    query = Message.query.filter_by(conversation_id=conversation.id)
    if omit_message_id:
        query = query.filter(Message.id != omit_message_id)
    rows = query.order_by(Message.created_at.desc(), Message.id.desc()).limit(current_app.config['CHAT_HISTORY_LIMIT']).all()
    messages = [{'role': m.role, 'content': m.content} for m in reversed(rows)]
    user = db.session.get(User, conversation.user_id)
    system = current_app.config['LLM_SYSTEM_PROMPT']
    if user:
        prefs = []
        if user.response_style == 'concise': prefs.append('Prefer concise answers unless more detail is requested.')
        elif user.response_style == 'detailed': prefs.append('Give thorough, well-structured explanations when useful.')
        if user.preferred_language and user.preferred_language != 'Auto': prefs.append(f'Respond in {user.preferred_language} unless asked otherwise.')
        if user.custom_instructions: prefs.append('User instructions: ' + user.custom_instructions)
        memories = Memory.query.filter_by(user_id=user.id).order_by(Memory.updated_at.desc()).limit(current_app.config.get('MEMORY_MAX_ITEMS', 50)).all() if user.memory_enabled else []
        if memories: prefs.append('Relevant things to remember about this user (use only when relevant; do not assume beyond these facts):\n' + '\n'.join('- ' + m.content for m in memories))
        if prefs: system += '\n\nPersonalization preferences:\n' + '\n'.join(prefs)
    return [{'role': 'system', 'content': system}, *messages]

def _extract_memories(user_id, text):
    """Conservatively save explicit first-person facts/preferences; never infer sensitive traits."""
    user = db.session.get(User, user_id)
    if not user or not user.memory_enabled: return
    import re
    patterns = [
        (r'\b(?:my name is|i am called) ([^.!?]{2,80})', 'identity'),
        (r'\b(?:i work as|my job is|i am a) ([^.!?]{2,100})', 'work'),
        (r'\b(?:i prefer|i like|i love|i enjoy) ([^.!?]{2,160})', 'preferences'),
        (r'\b(?:i am learning|i’m learning|im learning) ([^.!?]{2,120})', 'learning'),
        (r'\b(?:my goal is|i want to) ([^.!?]{2,160})', 'goals'),
        (r'\bremember that ([^.!?]{2,200})', 'general'),
    ]
    for pattern, category in patterns:
        match = re.search(pattern, text, re.I)
        if not match: continue
        value = match.group(1).strip(' ,;:')
        if not value or len(value) > 300: continue
        content = value[0].upper() + value[1:]
        if not Memory.query.filter_by(user_id=user_id, content=content).first():
            db.session.add(Memory(user_id=user_id, content=content, category=category, source='automatic'))
    db.session.commit()


def _sse(event, payload):
    return f"event: {event}\ndata: {json.dumps(payload, ensure_ascii=False)}\n\n"


@chat_bp.get('/models')
@jwt_required()
def models():
    installed = list_models()
    connected = bool(installed)
    default = current_app.config['OLLAMA_MODEL']
    if default not in installed:
        installed.insert(0, default)
    return jsonify(models=installed, default=default, connected=connected)


@chat_bp.post('/<int:conversation_id>/stream')
@jwt_required()
def stream_response(conversation_id):
    conversation = _owned(conversation_id)
    if not conversation:
        return jsonify(error='Conversation not found.'), 404
    data = request.get_json(silent=True) or {}
    content = str(data.get('content', '')).strip()
    model = str(data.get('model') or current_app.config['OLLAMA_MODEL']).strip()
    if not content:
        return jsonify(error='Message cannot be empty.'), 400
    if len(content) > 50000:
        return jsonify(error='Message exceeds the 50,000 character limit.'), 413
    if len(model) > 120 or not model:
        return jsonify(error='Invalid model name.'), 400

    user_message = Message(conversation_id=conversation.id, role='user', content=content)
    db.session.add(user_message)
    # Keep the placeholder title until the first assistant response succeeds.
    db.session.commit()
    user_message_data = user_message.to_dict()
    history = _history(conversation)

    @stream_with_context
    def generate():
        full_answer = []
        usage = {}
        try:
            yield _sse('start', {'conversation_id': conversation_id, 'model': model, 'user_message': user_message_data})
            for item in stream_chat(history, model):
                if isinstance(item, dict):
                    usage = item
                else:
                    full_answer.append(item)
                    yield _sse('token', {'content': item})
            answer = ''.join(full_answer).strip()
            if not answer:
                raise LLMError('The model returned an empty response. Try again.')
            assistant_message = Message(
                conversation_id=conversation_id, role='assistant', content=answer,
                model_name=model, prompt_tokens=usage.get('prompt_tokens'),
                completion_tokens=usage.get('completion_tokens'),
            )
            db.session.add(assistant_message)
            _extract_memories(conversation.user_id, content)
            if conversation.title == 'New chat':
                conversation.title = content[:60].strip() + ('…' if len(content) > 60 else '')
            conversation.updated_at = db.func.now()
            db.session.commit()
            yield _sse('done', {'message': assistant_message.to_dict(), 'usage': usage})
        except GeneratorExit:
            db.session.rollback()
            raise
        except Exception as exc:
            db.session.rollback()
            message = str(exc) if isinstance(exc, LLMError) else 'An unexpected error occurred while generating the response.'
            yield _sse('error', {'error': message})
        finally:
            db.session.remove()

    return Response(generate(), mimetype='text/event-stream', headers={
        'Cache-Control': 'no-cache, no-transform', 'X-Accel-Buffering': 'no',
        'Connection': 'keep-alive'
    })


@chat_bp.post('/<int:conversation_id>/regenerate')
@jwt_required()
def regenerate(conversation_id):
    conversation = _owned(conversation_id)
    if not conversation:
        return jsonify(error='Conversation not found.'), 404
    last = Message.query.filter_by(conversation_id=conversation_id).order_by(Message.created_at.desc(), Message.id.desc()).first()
    if not last or last.role != 'assistant':
        return jsonify(error='There is no assistant response to regenerate.'), 400
    db.session.delete(last)
    db.session.commit()
    prior_user = Message.query.filter_by(conversation_id=conversation_id, role='user').order_by(Message.created_at.desc(), Message.id.desc()).first()
    if not prior_user:
        return jsonify(error='No user message is available.'), 400
    # Reuse the normal stream endpoint without duplicating the user's last message.
    data = request.get_json(silent=True) or {}
    model = str(data.get('model') or current_app.config['OLLAMA_MODEL']).strip()
    history = _history(conversation)

    @stream_with_context
    def generate():
        full_answer, usage = [], {}
        try:
            yield _sse('start', {'conversation_id': conversation_id, 'model': model, 'regenerated': True})
            for item in stream_chat(history, model):
                if isinstance(item, dict): usage = item
                else:
                    full_answer.append(item)
                    yield _sse('token', {'content': item})
            answer = ''.join(full_answer).strip()
            if not answer: raise LLMError('The model returned an empty response. Try again.')
            saved = Message(conversation_id=conversation_id, role='assistant', content=answer,
                            model_name=model, prompt_tokens=usage.get('prompt_tokens'),
                            completion_tokens=usage.get('completion_tokens'))
            db.session.add(saved); conversation.updated_at = db.func.now(); db.session.commit()
            yield _sse('done', {'message': saved.to_dict(), 'usage': usage})
        except GeneratorExit:
            db.session.rollback(); raise
        except Exception as exc:
            db.session.rollback()
            yield _sse('error', {'error': str(exc) if isinstance(exc, LLMError) else 'Response regeneration failed.'})
        finally:
            db.session.remove()
    return Response(generate(), mimetype='text/event-stream', headers={'Cache-Control':'no-cache, no-transform','X-Accel-Buffering':'no'})
