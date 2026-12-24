import json
import pytest
from app.models.conversation import Conversation
from app.models.message import Message


def register_and_create_chat(client):
    response = client.post('/api/auth/register', json={
        'name': 'Phase Two', 'email': 'phase2@example.com', 'password': 'password123'
    })
    assert response.status_code == 201
    created = client.post('/api/conversations', json={})
    return created.json['conversation']['id']


def test_models_endpoint_returns_configured_default(client, monkeypatch):
    from app.routes import chat
    monkeypatch.setattr(chat, 'list_models', lambda: ['qwen3:1.7b', 'llama3.2:3b'])
    register_and_create_chat(client)
    response = client.get('/api/chat/models')
    assert response.status_code == 200
    assert response.json['connected'] is True
    assert 'qwen3:1.7b' in response.json['models']


def test_stream_chat_persists_user_and_assistant(client, monkeypatch):
    from app.routes import chat
    monkeypatch.setattr(chat, 'stream_chat', lambda messages, model: iter(['Hello ', 'from Nexora.', {'done': True, 'prompt_tokens': 12, 'completion_tokens': 5}]))
    cid = register_and_create_chat(client)
    response = client.post(f'/api/chat/{cid}/stream', json={'content': 'Hello', 'model': 'qwen3:1.7b'}, buffered=True)
    assert response.status_code == 200
    body = response.get_data(as_text=True)
    assert 'event: token' in body and 'Hello ' in body and 'event: done' in body
    detail = client.get(f'/api/conversations/{cid}').json['conversation']
    assert [m['role'] for m in detail['messages']] == ['user', 'assistant']
    assert detail['messages'][-1]['content'] == 'Hello from Nexora.'
    assert detail['messages'][-1]['model_name'] == 'qwen3:1.7b'
    assert detail['messages'][-1]['prompt_tokens'] == 12


def test_stream_requires_non_empty_message(client):
    cid = register_and_create_chat(client)
    response = client.post(f'/api/chat/{cid}/stream', json={'content': ' '})
    assert response.status_code == 400


def test_regenerate_replaces_latest_assistant(client, app, monkeypatch):
    from app.routes import chat
    cid = register_and_create_chat(client)
    client.post(f'/api/conversations/{cid}/messages', json={'role': 'user', 'content': 'Tell me a greeting'})
    from app.extensions import db
    with app.app_context():
        db.session.add(Message(conversation_id=cid, role='assistant', content='Old answer'))
        db.session.commit()
    monkeypatch.setattr(chat, 'stream_chat', lambda messages, model: iter(['New answer', {'done': True}]))
    response = client.post(f'/api/chat/{cid}/regenerate', json={'model': 'qwen3:1.7b'}, buffered=True)
    assert response.status_code == 200
    detail = client.get(f'/api/conversations/{cid}').json['conversation']
    assert [m['content'] for m in detail['messages']] == ['Tell me a greeting', 'New answer']


def test_chat_endpoint_enforces_conversation_ownership(client):
    cid = register_and_create_chat(client)
    client.post('/api/auth/logout')
    client.post('/api/auth/register', json={'name': 'Other', 'email': 'other-phase2@example.com', 'password': 'password123'})
    response = client.post(f'/api/chat/{cid}/stream', json={'content': 'private'})
    assert response.status_code == 404


def test_personalization_settings_and_memory_crud(client):
    register_and_create_chat(client)
    settings = client.get('/api/personalization')
    assert settings.status_code == 200
    assert settings.json['settings']['memory_enabled'] is True
    saved = client.put('/api/personalization', json={
        'memory_enabled': False, 'response_style': 'detailed',
        'preferred_language': 'English', 'custom_instructions': 'Use examples.'
    })
    assert saved.status_code == 200
    assert saved.json['settings']['memory_enabled'] is False
    created = client.post('/api/personalization/memories', json={'content': 'I prefer practical examples.', 'category': 'preferences'})
    assert created.status_code == 201
    memory_id = created.json['memory']['id']
    assert client.get('/api/personalization/memories').json['memories'][0]['content'] == 'I prefer practical examples.'
    assert client.delete(f'/api/personalization/memories/{memory_id}').status_code == 200


def test_memory_is_injected_into_chat_context(client, monkeypatch):
    from app.routes import chat
    register_and_create_chat(client)
    client.post('/api/personalization/memories', json={'content': 'I prefer short explanations.'})
    seen = {}
    def fake_stream(messages, model):
        seen['system'] = messages[0]['content']
        return iter(['Personalized answer'])
    monkeypatch.setattr(chat, 'stream_chat', fake_stream)
    cid = client.post('/api/conversations', json={}).json['conversation']['id']
    response = client.post(f'/api/chat/{cid}/stream', json={'content': 'Explain memory', 'model': 'qwen3:1.7b'}, buffered=True)
    assert response.status_code == 200
    assert 'I prefer short explanations.' in seen['system']


def test_automatic_memory_capture_after_success(client, monkeypatch):
    from app.routes import chat
    register_and_create_chat(client)
    monkeypatch.setattr(chat, 'stream_chat', lambda messages, model: iter(['Got it.']))
    cid = client.post('/api/conversations', json={}).json['conversation']['id']
    response = client.post(f'/api/chat/{cid}/stream', json={'content': 'I prefer concise answers.', 'model': 'qwen3:1.7b'}, buffered=True)
    assert response.status_code == 200
    memories = client.get('/api/personalization/memories').json['memories']
    assert any('concise answers' in m['content'] for m in memories)
