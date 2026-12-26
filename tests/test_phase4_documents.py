from pathlib import Path

from app.services.document_service import split_chunks, SUPPORTED_EXTENSIONS


def test_supported_document_extensions():
    assert {'pdf', 'docx', 'pptx', 'xlsx', 'csv', 'txt', 'md'} == SUPPORTED_EXTENSIONS


def test_split_chunks_preserves_text_and_overlap():
    text = ' '.join(f'word{i}' for i in range(600))
    chunks = split_chunks(text, size=500, overlap=80)
    assert len(chunks) > 1
    assert chunks[0].startswith('word0')
    assert chunks[-1].endswith('word599')
    assert all(len(chunk) <= 500 for chunk in chunks)


def test_split_chunks_empty_input():
    assert split_chunks('  \n  ') == []


def test_upload_document_and_use_it_in_chat(client, app, tmp_path, monkeypatch):
    import io
    from app.routes import chat

    app.config['DOCUMENT_UPLOAD_DIR'] = str(tmp_path / 'private_uploads')
    app.config['DOCUMENT_MAX_BYTES'] = 12 * 1024 * 1024
    app.config['OLLAMA_EMBED_MODEL'] = ''
    response = client.post('/api/auth/register', json={
        'name': 'Document User', 'email': 'documents@example.com', 'password': 'password123'
    })
    assert response.status_code == 201
    upload = client.post('/api/documents', data={
        'file': (io.BytesIO(b'Nexora project policy: all project backups must be encrypted before storage.'), 'policy.txt')
    }, content_type='multipart/form-data')
    assert upload.status_code == 201
    assert upload.json['document']['chunk_count'] >= 1

    observed = {}
    def fake_stream(messages, model):
        observed['system'] = messages[0]['content']
        return iter(['The policy requires encrypted backups.'])
    monkeypatch.setattr(chat, 'stream_chat', fake_stream)
    cid = client.post('/api/conversations', json={}).json['conversation']['id']
    streamed = client.post(f'/api/chat/{cid}/stream', json={
        'content': 'What is the project policy for backups?', 'model': 'qwen3:1.7b'
    }, buffered=True)
    assert streamed.status_code == 200
    assert 'policy.txt' in observed['system']
    messages = client.get(f'/api/conversations/{cid}').json['conversation']['messages']
    assert messages[-1]['sources'][0]['filename'] == 'policy.txt'


def test_document_library_is_user_scoped(client, app, tmp_path):
    import io
    app.config['DOCUMENT_UPLOAD_DIR'] = str(tmp_path / 'private_uploads')
    app.config['DOCUMENT_MAX_BYTES'] = 12 * 1024 * 1024
    app.config['OLLAMA_EMBED_MODEL'] = ''
    client.post('/api/auth/register', json={'name': 'First', 'email': 'first@example.com', 'password': 'password123'})
    client.post('/api/documents', data={'file': (io.BytesIO(b'Private first user notes.'), 'notes.txt')}, content_type='multipart/form-data')
    client.post('/api/auth/logout')
    client.post('/api/auth/register', json={'name': 'Second', 'email': 'second@example.com', 'password': 'password123'})
    assert client.get('/api/documents').json['documents'] == []


def test_chat_specific_attachment_is_used_only_in_its_conversation_turn(client, app, tmp_path, monkeypatch):
    import io
    from app.routes import chat

    app.config['DOCUMENT_UPLOAD_DIR'] = str(tmp_path / 'private_uploads')
    app.config['DOCUMENT_MAX_BYTES'] = 12 * 1024 * 1024
    app.config['OLLAMA_EMBED_MODEL'] = ''
    client.post('/api/auth/register', json={
        'name': 'Attachment User', 'email': 'attachments@example.com', 'password': 'password123'
    })
    cid = client.post('/api/conversations', json={}).json['conversation']['id']
    upload = client.post(f'/api/chat/{cid}/attachments', data={
        'files': (io.BytesIO(b'Quarterly report: revenue increased by 18 percent.'), 'quarterly.txt')
    }, content_type='multipart/form-data')
    assert upload.status_code == 201
    attachment = upload.json['attachments'][0]

    observed = {}
    def fake_stream(messages, model):
        observed['system'] = messages[0]['content']
        return iter(['Revenue increased by 18 percent.'])
    monkeypatch.setattr(chat, 'stream_chat', fake_stream)
    response = client.post(f'/api/chat/{cid}/stream', json={
        'content': 'Summarize this file.', 'model': 'qwen3:1.7b', 'attachment_ids': [attachment['id']]
    }, buffered=True)
    assert response.status_code == 200
    assert 'quarterly.txt' in observed['system']
    messages = client.get(f'/api/conversations/{cid}').json['conversation']['messages']
    assert messages[0]['attachments'][0]['filename'] == 'quarterly.txt'


def test_chat_attachment_cannot_be_used_in_another_conversation(client, app, tmp_path):
    import io
    app.config['DOCUMENT_UPLOAD_DIR'] = str(tmp_path / 'private_uploads')
    client.post('/api/auth/register', json={
        'name': 'Scoped User', 'email': 'scoped@example.com', 'password': 'password123'
    })
    first = client.post('/api/conversations', json={}).json['conversation']['id']
    second = client.post('/api/conversations', json={}).json['conversation']['id']
    upload = client.post(f'/api/chat/{first}/attachments', data={
        'files': (io.BytesIO(b'Private conversation attachment.'), 'private.txt')
    }, content_type='multipart/form-data')
    attachment_id = upload.json['attachments'][0]['id']
    rejected = client.post(f'/api/chat/{second}/stream', json={
        'content': 'Read this.', 'attachment_ids': [attachment_id]
    })
    assert rejected.status_code == 400
