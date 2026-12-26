# Changelog

## Phase 2 — AI Chat Engine

- Connected Nexora to Ollama through a dedicated LLM service.
- Added model discovery and model selection.
- Added streamed assistant responses over Server-Sent Events.
- Added persistent conversation context and configurable system prompt.
- Added response regeneration, stop generation, copy response, and Markdown/code rendering.
- Stored model and token usage metadata on assistant messages.
- Improved conversation actions and model connection status in the UI.
- Added Phase 2 API tests and setup documentation.


## Phase 3 — Memory & Personalization

- Added per-user memory storage with manual add/delete and review controls.
- Added conservative automatic capture of explicit user facts and preferences after successful generations.
- Added memory enable/disable control.
- Added response style, preferred language, and custom instructions.
- Injected enabled memories and personalization preferences into chat context.
- Added database migration and API tests.

## Phase 4 — Document Intelligence & RAG
- Added a private per-user document library with upload, list, and delete APIs.
- Added text extraction for PDF, DOCX, PPTX, XLSX, CSV, TXT, and Markdown files.
- Added overlapping text chunking, optional Ollama vector embeddings, and lexical fallback retrieval.
- Relevant document excerpts are injected into chat context with prompt-injection-resistant handling guidance.
- Assistant messages persist source metadata and display source filename/page references in chat.
- Added a Knowledge base UI for uploading, indexing, reviewing, and deleting documents.
- Added a database migration for documents, document chunks, and message source metadata.


## Phase 4.1 — Chat-specific attachments

- Added an attachment button directly in the message composer.
- Added conversation-scoped upload and removal endpoints for PDF, DOCX, PPTX, XLSX, CSV, TXT, and Markdown files.
- Extracted attachment text locally and injected it only into the corresponding message generation context.
- Persisted attachment metadata on user messages and restored it when conversations are reopened.
- Regeneration reuses the original user message attachments.
- Added per-user/per-conversation storage, upload limits, and cleanup when a conversation is deleted.
- Added a database migration and attachment API tests.
