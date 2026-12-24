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
