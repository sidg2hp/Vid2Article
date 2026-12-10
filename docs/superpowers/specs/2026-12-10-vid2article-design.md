# Vid2Article — Complete Implementation Design

## Intent & why

The existing repo is a minimal Django app that turns one YouTube URL into one blog
post. The project description (and the user's request) asks for the full platform:

- YouTube ingestion → audio extraction (FFmpeg) → transcription (AssemblyAI) →
  long-form article generation (Ollama).
- Transcript-based RAG: contextual Q&A, semantic search, summarization, quiz
  generation, and interactive mind maps, all grounded in the source video.
- Transcript indexing, AI inference, CRUD workflows, user authentication, and
  persistent content management.

This document records the how, so the plan can be written without further
round-trips.

## Goals

- Ship the complete feature set end-to-end behind a cohesive UI.
- Ground every AI answer in retrieved transcript chunks, with source citations.
- Stay local-first: no paid compute beyond AssemblyAI; Ollama runs locally.
- Remain testable offline: `python manage.py test` must pass with no YouTube,
  AssemblyAI, FFmpeg, or Ollama available.

## Non-goals

- No external vector database (Chroma/FAISS/Pinecone).
- No Celery/Redis worker stack.
- No React/Vue SPA rewrite.
- No multi-user sharing or social features.

## Anti-goals

- The app must not require a running LLM to start up or to be tested.
- Generated answers must never be produced without retrieved transcript context
  (no ungrounded completion).

## Constraints

- Django on SQLite (existing choice, kept).
- Windows dev environment.
- Heavy external services (YouTube, AssemblyAI, Ollama, FFmpeg) are unavailable
  in this build sandbox, so the pipeline must degrade gracefully and every AI
  service must have a deterministic fallback used by tests.

## Approaches considered

1. **Chosen — Ollama embeddings + SQLite chunk index + thread job queue + Django
   templates/vanilla JS.** Embed chunks via Ollama's `/api/embeddings`, store the
   vector as JSON on a `TranscriptChunk` row, retrieve with numpy cosine
   similarity over a video's chunks. Ingest runs in a background thread with a
   polled status field. UI is server-rendered templates plus vanilla JS, Tailwind,
   and a small custom stylesheet.
2. External vector DB (Chroma): heavier deps and an extra service, unnecessary at
   single-user scale.
3. Celery + Redis for async: production-grade but heavy infra for a local-first
   project; a thread pool covers it.
4. React/Vue SPA + Django REST Framework: larger rewrite and build tooling;
   vanilla JS keeps the existing stack and ships faster.

## Design

### Data model (`blog_generator/models.py`)

- `Video`: user (FK), youtube_link, youtube_title, video_id, duration,
  thumbnail_url, transcript (text), transcript_segments (JSON list of
  `{start, end, text}`), status (one of queued, downloading, transcribing,
  indexing, generating, completed, failed), error_message, created_at, updated_at.
- `TranscriptChunk`: video (FK), index, text, start, end, embedding (JSON list of
  floats); unique together (video, index).
- `Article`: video (OneToOne), user (FK), title, content (Markdown), summary,
  quiz (JSON), mindmap (JSON), created_at, updated_at.

The existing `BlogPost` model is replaced by this richer set via migrations; its
data is author test data and not preserved.

### Services (`blog_generator/services/`)

- `media.py` — yt-dlp metadata + bestaudio download; FFmpeg convert to 16 kHz mono
  mp3 for AssemblyAI.
- `transcription.py` — AssemblyAI transcription; raises a clear error with no key.
- `ai.py` — Ollama HTTP client (`/api/generate`, `/api/chat`, `/api/embeddings`)
  with timeouts and JSON parsing.
- `embeddings.py` — Ollama embeddings (model from `OLLAMA_EMBED_MODEL`, default
  `nomic-embed-text`) with a deterministic hashing fallback when Ollama is absent.
- `indexing.py` — split transcript into overlapping chunks, embed, persist.
- `vectorstore.py` — load chunks and return top-k by cosine similarity.
- `rag.py` — grounded Q&A with citations, summarization, quiz generation, mind-map
  generation. Each builds a prompt from retrieved/context chunks and returns
  structured JSON; deterministic fallbacks exist for tests.
- `pipeline.py` — orchestrates ingest stages and updates `Video.status`.
- `jobs.py` — thread-pool background job manager (submit + poll).

### API (`blog_generator/api.py` + URL routes)

- `POST /api/videos/` — submit URL, start background ingest, return `{id, status}`.
- `GET  /api/videos/` — list the user's videos.
- `GET  /api/videos/<id>/` — detail (article, chunk count, transcript).
- `GET  /api/videos/<id>/status/` — poll pipeline status.
- `DELETE /api/videos/<id>/` — delete video + chunks + article.
- `PATCH /api/articles/<id>/` — edit article title/content.
- `POST /api/videos/<id>/ask/` — RAG Q&A `{question}` → `{answer, sources[]}`.
- `POST /api/videos/<id>/summarize/` → `{summary}`.
- `POST /api/videos/<id>/quiz/` → `{quiz: {questions: [{q, options[], answer,
  explanation}]}}`.
- `POST /api/videos/<id>/mindmap/` → `{mindmap: {nodes[], edges[]}}`.
- `GET  /api/search/?q=` — semantic search across the user's indexed videos.

### Frontend (`templates/` + `static/`)

- Base template with navbar (brand, Saved, Logout).
- Dashboard: ingest form (URL input + status polling) and saved-video list.
- Workspace page with tabs: Article (view/edit/save Markdown, download `.md`),
  Ask (chat UI with citations), Search, Summary, Quiz (interactive answer check),
  Mind Map (interactive SVG tree with pan/zoom).
- Distinctive editorial identity — ink/burgundy palette, serif display, warm paper
  background, hairline rules (extends the existing `WEB_DEMO.md` direction) — not
  the generic Tailwind blue.

### Auth & persistence

- Keep Django session auth (login/signup/logout), scoped per `request.user`.
- All AI features run over JSON endpoints protected by `@login_required` + CSRF.

## Left to the builder (my calls)

- Exact prompt wording and fallback heuristics.
- Chunk size (~1,800 chars, 15% overlap), top-k = 5, quiz = 5 questions,
  mind-map depth = 3.
- Visual/typographic details of the UI.
