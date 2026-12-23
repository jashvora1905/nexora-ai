from datetime import datetime, timezone
from app.extensions import db
class Conversation(db.Model):
    __tablename__ = 'conversations'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    title = db.Column(db.String(160), nullable=False, default='New chat')
    created_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False, index=True)
    user = db.relationship('User', back_populates='conversations')
    messages = db.relationship('Message', back_populates='conversation', cascade='all, delete-orphan', order_by='(Message.created_at, Message.id)')
    def to_dict(self, include_messages=False):
        data = {'id': self.id, 'title': self.title, 'created_at': self.created_at.isoformat(), 'updated_at': self.updated_at.isoformat()}
        if include_messages: data['messages'] = [m.to_dict() for m in self.messages]
        return data
