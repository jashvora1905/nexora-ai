from datetime import datetime, timezone
from app.extensions import db


class ChatAttachment(db.Model):
    __tablename__ = 'chat_attachments'
    id = db.Column(db.Integer, primary_key=True)
    conversation_id = db.Column(db.Integer, db.ForeignKey('conversations.id', ondelete='CASCADE'), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    filename = db.Column(db.String(255), nullable=False)
    stored_name = db.Column(db.String(80), nullable=False, unique=True)
    file_type = db.Column(db.String(20), nullable=False)
    size_bytes = db.Column(db.Integer, nullable=False, default=0)
    extracted_text = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)

    def to_dict(self):
        return {
            'id': self.id, 'filename': self.filename, 'file_type': self.file_type,
            'size_bytes': self.size_bytes, 'created_at': self.created_at.isoformat()
        }
