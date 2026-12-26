"""Local document extraction, chunking and hybrid retrieval for Nexora RAG."""
import csv
import json
import math
import re
from pathlib import Path

import requests
from flask import current_app

from app.extensions import db
from app.models.document import Document, DocumentChunk

SUPPORTED_EXTENSIONS = {'pdf', 'docx', 'pptx', 'xlsx', 'csv', 'txt', 'md'}


def extract_document(path, extension):
    extension = extension.lower()
    if extension == 'pdf':
        from pypdf import PdfReader
        reader = PdfReader(str(path))
        pages = []
        for index, page in enumerate(reader.pages, 1):
            text = page.extract_text() or ''
            if text.strip(): pages.append((text, index))
        return pages
    if extension == 'docx':
        from docx import Document as WordDocument
        doc = WordDocument(str(path))
        blocks = [p.text for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                blocks.append(' | '.join(cell.text.strip() for cell in row.cells))
        return [('\n'.join(blocks), None)]
    if extension == 'pptx':
        from pptx import Presentation
        prs = Presentation(str(path))
        return [('\n'.join(shape.text for shape in slide.shapes if getattr(shape, 'has_text_frame', False) and shape.text.strip()), i)
                for i, slide in enumerate(prs.slides, 1)]
    if extension == 'xlsx':
        from openpyxl import load_workbook
        wb = load_workbook(str(path), read_only=True, data_only=True)
        pages = []
        for sheet in wb.worksheets:
            lines = [f'Sheet: {sheet.title}']
            for row in sheet.iter_rows(values_only=True):
                values = [str(v) for v in row if v is not None]
                if values: lines.append(' | '.join(values))
            pages.append(('\n'.join(lines), None))
        wb.close()
        return pages
    if extension == 'csv':
        with open(path, 'r', encoding='utf-8-sig', errors='replace', newline='') as handle:
            return [('\n'.join(' | '.join(row) for row in csv.reader(handle)), None)]
    return [(Path(path).read_text(encoding='utf-8-sig', errors='replace'), None)]


def split_chunks(text, size=1100, overlap=160):
    text = re.sub(r'\s+', ' ', text).strip()
    if not text: return []
    chunks, start = [], 0
    while start < len(text):
        end = min(len(text), start + size)
        if end < len(text):
            boundary = text.rfind(' ', start + size // 2, end)
            if boundary > start: end = boundary
        piece = text[start:end].strip()
        if piece: chunks.append(piece)
        if end >= len(text): break
        start = max(end - overlap, start + 1)
    return chunks


def _embed_batch(texts):
    """Embed a batch in one Ollama request; return None values when unavailable."""
    model = current_app.config.get('OLLAMA_EMBED_MODEL', '')
    if not model or not texts: return [None] * len(texts)
    base = current_app.config['OLLAMA_BASE_URL'].rstrip('/')
    try:
        response = requests.post(base + '/api/embed', json={'model': model, 'input': texts}, timeout=45)
        if response.status_code == 404:
            # Older Ollama versions expose only the single-input endpoint.
            vectors = []
            for text in texts:
                old = requests.post(base + '/api/embeddings', json={'model': model, 'prompt': text}, timeout=20)
                old.raise_for_status(); vectors.append(old.json().get('embedding'))
        else:
            response.raise_for_status()
            vectors = response.json().get('embeddings') or []
        return [json.dumps(vector) if vector else None for vector in vectors] + [None] * max(0, len(texts) - len(vectors))
    except (requests.RequestException, ValueError, TypeError):
        current_app.logger.info('Ollama embedding model unavailable; using lexical document retrieval.')
        return [None] * len(texts)


def _embed(text):
    return (_embed_batch([text]) or [None])[0]


def ingest_document(document, path):
    pages = extract_document(path, document.file_type)
    prepared = []
    for text, page_number in pages:
        prepared.extend((chunk, page_number) for chunk in split_chunks(text))
    if not prepared:
        raise ValueError('No readable text was found in this file. Scanned PDFs may need OCR before upload.')
    embeddings = []
    texts = [chunk for chunk, _ in prepared]
    for offset in range(0, len(texts), 32):
        embeddings.extend(_embed_batch(texts[offset:offset + 32]))
    for index, ((chunk, page_number), embedding) in enumerate(zip(prepared, embeddings)):
        db.session.add(DocumentChunk(document_id=document.id, chunk_index=index, content=chunk,
                                     page_number=page_number, embedding_json=embedding))
    document.chunk_count = len(prepared)
    document.status = 'ready'
    db.session.commit()
    return len(prepared)

def _tokens(text):
    return set(re.findall(r'[a-z0-9_]{2,}', text.lower()))


def _cosine(a, b):
    if not a or not b or len(a) != len(b): return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    return dot / (norm_a * norm_b) if norm_a and norm_b else 0.0


def retrieve(user_id, query, limit=5):
    rows = (DocumentChunk.query.join(Document).filter(Document.user_id == user_id, Document.status == 'ready').all())
    if not rows: return []
    query_terms = _tokens(query)
    query_vector_json = _embed(query)
    query_vector = json.loads(query_vector_json) if query_vector_json else None
    scored = []
    for chunk in rows:
        terms = _tokens(chunk.content)
        lexical = len(query_terms & terms) / max(1, len(query_terms))
        semantic = 0.0
        if query_vector and chunk.embedding_json:
            try: semantic = _cosine(query_vector, json.loads(chunk.embedding_json))
            except (ValueError, TypeError): pass
        score = (0.72 * semantic + 0.28 * lexical) if query_vector else lexical
        if score > 0: scored.append((score, chunk))
    scored.sort(key=lambda item: item[0], reverse=True)
    results, seen_docs = [], {}
    for score, chunk in scored:
        if chunk.document_id not in seen_docs: seen_docs[chunk.document_id] = 0
        if seen_docs[chunk.document_id] >= 3: continue
        seen_docs[chunk.document_id] += 1
        results.append({'document_id': chunk.document_id, 'filename': chunk.document.filename,
                        'page_number': chunk.page_number, 'content': chunk.content, 'score': round(score, 4)})
        if len(results) >= limit: break
    return results
