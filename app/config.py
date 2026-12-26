import os
from datetime import timedelta
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")
class Config:
    SECRET_KEY = os.getenv('SECRET_KEY', 'dev-only-change-this-secret')
    SQLALCHEMY_DATABASE_URI = os.getenv('DATABASE_URL', f'sqlite:///{BASE_DIR / "nexora.db"}')
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    JWT_SECRET_KEY = os.getenv('JWT_SECRET_KEY', 'dev-only-change-jwt-secret')
    JWT_TOKEN_LOCATION = ['cookies']
    JWT_ACCESS_COOKIE_NAME = 'nexora_access_token'
    JWT_REFRESH_COOKIE_NAME = 'nexora_refresh_token'
    JWT_COOKIE_CSRF_PROTECT = True
    JWT_COOKIE_SECURE = os.getenv('COOKIE_SECURE', 'false').lower() == 'true'
    JWT_COOKIE_SAMESITE = 'Lax'
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(hours=8)
    MAX_CONTENT_LENGTH = 64 * 1024 * 1024
    OLLAMA_BASE_URL = os.getenv('OLLAMA_BASE_URL', 'http://127.0.0.1:11434')
    OLLAMA_MODEL = os.getenv('OLLAMA_MODEL', 'qwen3:1.7b')
    OLLAMA_TIMEOUT = int(os.getenv('OLLAMA_TIMEOUT', '180'))
    CHAT_HISTORY_LIMIT = int(os.getenv('CHAT_HISTORY_LIMIT', '24'))
    MEMORY_MAX_ITEMS = int(os.getenv('MEMORY_MAX_ITEMS', '50'))
    DOCUMENT_UPLOAD_DIR = os.getenv('DOCUMENT_UPLOAD_DIR', str(BASE_DIR / 'uploads'))
    DOCUMENT_MAX_BYTES = int(os.getenv('DOCUMENT_MAX_BYTES', str(12 * 1024 * 1024)))
    CHAT_ATTACHMENT_MAX_FILES = int(os.getenv('CHAT_ATTACHMENT_MAX_FILES', '5'))
    CHAT_ATTACHMENT_MAX_TEXT_CHARS = int(os.getenv('CHAT_ATTACHMENT_MAX_TEXT_CHARS', '60000'))
    OLLAMA_EMBED_MODEL = os.getenv('OLLAMA_EMBED_MODEL', 'nomic-embed-text')
    RAG_TOP_K = int(os.getenv('RAG_TOP_K', '5'))
    LLM_SYSTEM_PROMPT = os.getenv('LLM_SYSTEM_PROMPT', 'You are Nexora, a helpful, clear, and thoughtful AI assistant. Be accurate, acknowledge uncertainty, and format answers for readability.')
