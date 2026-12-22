import re
from flask import Blueprint, request, jsonify
from flask_jwt_extended import create_access_token, set_access_cookies, unset_jwt_cookies, jwt_required, get_jwt_identity, get_csrf_token
from app.extensions import db
from app.models.user import User

auth_bp = Blueprint('auth', __name__)
EMAIL_RE = re.compile(r'^[^\s@]+@[^\s@]+\.[^\s@]+$')
@auth_bp.post('/register')
def register():
    data = request.get_json(silent=True) or {}
    name, email, password = (str(data.get(k, '')).strip() for k in ('name','email','password'))
    email = email.lower()
    if not name or len(name) > 80: return jsonify(error='Name is required (max 80 characters).'), 400
    if not EMAIL_RE.match(email) or len(email) > 254: return jsonify(error='Enter a valid email address.'), 400
    if len(password) < 8: return jsonify(error='Password must contain at least 8 characters.'), 400
    if User.query.filter_by(email=email).first(): return jsonify(error='An account with this email already exists.'), 409
    user = User(name=name, email=email); user.set_password(password)
    db.session.add(user); db.session.commit()
    response = jsonify(user=user.to_dict(), message='Account created successfully.')
    set_access_cookies(response, create_access_token(identity=str(user.id)))
    return response, 201
@auth_bp.post('/login')
def login():
    data = request.get_json(silent=True) or {}
    email = str(data.get('email','')).strip().lower(); password = str(data.get('password',''))
    user = User.query.filter_by(email=email).first()
    if not user or not user.check_password(password): return jsonify(error='Invalid email or password.'), 401
    response = jsonify(user=user.to_dict())
    set_access_cookies(response, create_access_token(identity=str(user.id)))
    return response
@auth_bp.post('/logout')
def logout():
    response = jsonify(message='Logged out successfully.'); unset_jwt_cookies(response); return response
@auth_bp.get('/me')
@jwt_required()
def me():
    user = db.session.get(User, int(get_jwt_identity()))
    if not user: return jsonify(error='User not found.'), 404
    return jsonify(user=user.to_dict())
