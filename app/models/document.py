from datetime import datetime, timezone
from app.extensions import db


class Document(db.Model):
    __tablename__ = 'documents'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id', ondelete='CASCADE'), nullable=False, index=True)
    filename = db.Column(db.String(255), nullable=False)
    stored_name = db.Column(db.String(80), nullable=False, unique=True)
    file_type = db.Column(db.String(20), nullable=False)
    size_bytes = db.Column(db.Integer, nullable=False, default=0)
    status = db.Column(db.String(20), nullable=False, default='ready')
    chunk_count = db.Column(db.Integer, nullable=False, default=0)
    created_at = db.Column(db.DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    chunks = db.relationship('DocumentChunk', back_populates='document', cascade='all, delete-orphan', order_by='DocumentChunk.chunk_index')

    def to_dict(self):
        return {'id': self.id, 'filename': self.filename, 'file_type': self.file_type,
                'size_bytes': self.size_bytes, 'status': self.status, 'chunk_count': self.chunk_count,
                'created_at': self.created_at.isoformat()}


class DocumentChunk(db.Model):
    __tablename__ = 'document_chunks'
    id = db.Column(db.Integer, primary_key=True)
    document_id = db.Column(db.Integer, db.ForeignKey('documents.id', ondelete='CASCADE'), nullable=False, index=True)
    chunk_index = db.Column(db.Integer, nullable=False)
    content = db.Column(db.Text, nullable=False)
    page_number = db.Column(db.Integer, nullable=True)
    embedding_json = db.Column(db.Text, nullable=True)
    document = db.relationship('Document', back_populates='chunks')
