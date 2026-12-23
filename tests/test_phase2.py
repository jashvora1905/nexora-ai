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
