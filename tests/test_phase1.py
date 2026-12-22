def register(client,email='test@example.com'):
    return client.post('/api/auth/register',json={'name':'Test User','email':email,'password':'password123'})
def test_register_login_and_me(client):
    response=register(client); assert response.status_code==201
    assert client.get('/api/auth/me').status_code==200
    client.post('/api/auth/logout')
    assert client.post('/api/auth/login',json={'email':'test@example.com','password':'password123'}).status_code==200
def test_conversation_persistence_and_ownership(client):
    register(client)
    created=client.post('/api/conversations',json={'title':'Project notes'}); assert created.status_code==201
    cid=created.json['conversation']['id']
    assert client.post(f'/api/conversations/{cid}/messages',json={'role':'user','content':'Hello'}).status_code==201
    detail=client.get(f'/api/conversations/{cid}'); assert detail.json['conversation']['messages'][0]['content']=='Hello'
    client.post('/api/auth/logout'); register(client,'other@example.com')
    assert client.get(f'/api/conversations/{cid}').status_code==404
def test_password_validation(client):
    response=client.post('/api/auth/register',json={'name':'Test','email':'bad','password':'123'})
    assert response.status_code==400
