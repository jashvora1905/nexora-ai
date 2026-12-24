from datetime import datetime, timezone
from werkzeug.security import generate_password_hash, check_password_hash
from app.extensions import db
class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(254), unique=True, nullable=False, index=True)
    name = db.Column(db.String(80), nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    memory_enabled = db.Column(db.Boolean, nullable=False, default=True)
    custom_instructions = db.Column(db.Text, nullable=False, default='')
    response_style = db.Column(db.String(30), nullable=False, default='balanced')
    preferred_language = db.Column(db.String(60), nullable=False, default='Auto')
    created_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    conversations = db.relationship('Conversation', back_populates='user', cascade='all, delete-orphan')
    def set_password(self, password): self.password_hash = generate_password_hash(password)
    def check_password(self, password): return check_password_hash(self.password_hash, password)
    def to_dict(self): return {'id': self.id, 'name': self.name, 'email': self.email}
