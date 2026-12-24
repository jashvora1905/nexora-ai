from datetime import datetime, timezone
from app.extensions import db

class Memory(db.Model):
    __tablename__ = 'memories'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    content = db.Column(db.String(500), nullable=False)
    category = db.Column(db.String(40), nullable=False, default='general')
    source = db.Column(db.String(20), nullable=False, default='manual')
    created_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)
    user = db.relationship('User', backref=db.backref('memories', cascade='all, delete-orphan', lazy=True))
    def to_dict(self):
        return {'id': self.id, 'content': self.content, 'category': self.category, 'source': self.source, 'created_at': self.created_at.isoformat()}
