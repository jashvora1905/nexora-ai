from datetime import datetime, timezone
from app.extensions import db


class Message(db.Model):
    __tablename__ = 'messages'
    id = db.Column(db.Integer, primary_key=True)
    conversation_id = db.Column(db.Integer, db.ForeignKey('conversations.id', ondelete='CASCADE'), nullable=False, index=True)
    role = db.Column(db.String(20), nullable=False)
    content = db.Column(db.Text, nullable=False)
    model_name = db.Column(db.String(120), nullable=True)
    prompt_tokens = db.Column(db.Integer, nullable=True)
    completion_tokens = db.Column(db.Integer, nullable=True)
    sources_json = db.Column(db.Text, nullable=True)
    attachments_json = db.Column(db.Text, nullable=True)
    created_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    conversation = db.relationship('Conversation', back_populates='messages')

    def to_dict(self):
        return {
            'id': self.id, 'role': self.role, 'content': self.content,
            'model_name': self.model_name, 'prompt_tokens': self.prompt_tokens,
            'completion_tokens': self.completion_tokens,
            'sources': __import__('json').loads(self.sources_json) if self.sources_json else [],
            'attachments': __import__('json').loads(self.attachments_json) if self.attachments_json else [],
            'created_at': self.created_at.isoformat()
        }
