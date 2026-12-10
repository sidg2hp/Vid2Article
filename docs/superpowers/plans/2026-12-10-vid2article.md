# Vid2Article — Full Platform Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn the minimal YouTube→blog app into the full platform described: transcript-indexed RAG (grounded Q&A, semantic search, summarization, quiz, mind maps), long-form article generation, background ingest, CRUD, auth, and persistent content.

**Architecture:** A Django service layer (`blog_generator/services/`) separates media processing, transcription, AI inference, embeddings, indexing, retrieval, and the ingest pipeline. Transcripts are chunked and embedded (Ollama, with a deterministic hashing fallback) into `TranscriptChunk` rows; retrieval is numpy cosine similarity over a video's chunks. Ingest runs in a background thread pool with a polled `Video.status`. The UI is server-rendered templates + vanilla JS over JSON endpoints.

**Tech Stack:** Django 5.2 (SQLite), yt-dlp + FFmpeg, AssemblyAI, Ollama (HTTP API), numpy, requests, python-dotenv, Tailwind (CDN) + custom CSS, vanilla JS.

**Spec:** [docs/superpowers/specs/2026-12-10-vid2article-design.md](../specs/2026-12-10-vid2article-design.md)

## Global Constraints

- Python 3.12 (via `uv`) or 3.10; Django 5.2 LTS on SQLite.
- Env vars: `ASSEMBLYAI_API_KEY`, `OLLAMA_MODEL` (default `llama3`), `OLLAMA_EMBED_MODEL` (default `nomic-embed-text`), `OLLAMA_HOST` (default `http://localhost:11434`), `FFMPEG_PATH` (optional; used by yt-dlp).
- Chunk size 1,800 chars, 15% overlap (270 chars); retrieval top-k = 5; quiz = 5 questions; mind-map depth = 3.
- Tests use Django `TestCase` via `python manage.py test`; no external services (YouTube/AssemblyAI/Ollama/FFmpeg) may be required.
- All generated answers must be grounded in retrieved chunks; deterministic fallbacks produce valid structures offline.
- Every task ends with a `git commit`; commit messages use conventional prefixes.

## Review Focus

1. **Invalid/empty YouTube URL** → returns a clean 400 with a message; never a 500 traceback. (Task 5, 7)
2. **Missing AssemblyAI key** → transcription stage fails with a clear message; `Video.status == failed` and `error_message` set. (Task 5, 6)
3. **Ollama offline** → embedding/generation fall back; `/ask`, `/summarize`, `/quiz`, `/mindmap` still return valid structure. (Task 3, 4, 7)
4. **Very short transcript (≤ 1 chunk)** → indexing and RAG still work on the single chunk. (Task 3, 4)
5. **Non-owner access** to another user's video/article → 404, never a leak. (Task 7)

---

### Task 1: Environment & project scaffolding

**Files:**
- Create: `.env.example`, `static/css/app.css` (empty placeholder), `static/js/.gitkeep`
- Modify: `requirements.txt`, `ai_blog_app/settings.py`

**Interfaces:**
- Produces: a runnable project — `python manage.py check` passes; settings expose `settings.ASSEMBLYAI_API_KEY`, `settings.OLLAMA_HOST`, `settings.OLLAMA_MODEL`, `settings.OLLAMA_EMBED_MODEL`, `settings.FFMPEG_PATH`.

- [ ] **Step 1: Create a venv and install dependencies**

Run: `uv venv .venv --python 3.12` then `uv pip install --python .venv/Scripts/python.exe Django==5.2.* assemblyai yt-dlp requests numpy python-dotenv`
Expected: `python manage.py check` (via `.venv`) reports no errors after settings changes below.

- [ ] **Step 2: Rewrite `requirements.txt`**

Exact contents (unpinned majors): `Django>=5.2,<6.0`, `assemblyai>=0.30`, `yt-dlp>=2024.0`, `requests>=2.28`, `numpy>=1.24`, `python-dotenv>=1.0`.

- [ ] **Step 3: Update `ai_blog_app/settings.py`**

Read env via `dotenv`: `SECRET_KEY` (env with fallback), `DEBUG` (env default True), `ALLOWED_HOSTS` (env list). Add `STATICFILES_DIRS = [BASE_DIR / 'static']`. Add module attrs `ASSEMBLYAI_API_KEY`, `OLLAMA_HOST`, `OLLAMA_MODEL`, `OLLAMA_EMBED_MODEL`, `FFMPEG_PATH` (empty string default). Keep existing DB/installed-apps/middleware/templates/logging.

- [ ] **Step 4: Create `.env.example`**

Document the five env vars with example values and comments.

- [ ] **Step 5: Verify and commit**

Run: `.venv/Scripts/python.exe manage.py check`
Expected: `System check identified no issues (0 silenced).`

```bash
git add -A && git commit -m "chore: scaffold env config and dependencies"
```

---

### Task 2: Data models & migrations

**Files:**
- Create: `blog_generator/migrations/0002_video_transcriptchunk_article.py`
- Modify: `blog_generator/models.py`, `blog_generator/admin.py`
- Test: `blog_generator/tests.py`

**Interfaces:**
- Produces: `Video` (`user`, `youtube_link`, `youtube_title`, `video_id`, `duration`, `thumbnail_url`, `transcript`, `transcript_segments` JSON, `status` choices `queued|downloading|transcribing|indexing|generating|completed|failed`, `error_message`, timestamps), `TranscriptChunk` (`video` FK related_name `chunks`, `index`, `text`, `start`, `end`, `embedding` JSON, unique `(video, index)`), `Article` (`video` OneToOne related_name `article`, `user`, `title`, `content`, `summary`, `quiz` JSON, `mindmap` JSON, timestamps). Delete legacy `BlogPost`.

- [ ] **Step 1: Write failing tests**

```python
class ModelTests(TestCase):
    def test_video_chunks_and_article_cascade(self):
        u = User.objects.create_user("a", password="x")
        v = Video.objects.create(user=u, youtube_link="https://youtu.be/abc")
        Article.objects.create(user=u, video=v, title="t", content="c")
        TranscriptChunk.objects.create(video=v, index=0, text="hello", embedding=[0.1])
        self.assertEqual(v.chunks.count(), 1)
        self.assertEqual(v.article.title, "t")
        v.delete()
        self.assertEqual(TranscriptChunk.objects.count(), 0)
        self.assertEqual(Article.objects.count(), 0)
```

- [ ] **Step 2: Run to verify failure**

Run: `.venv/Scripts/python.exe manage.py test blog_generator`
Expected: fails — `Video`, `Article`, `TranscriptChunk` not defined.

- [ ] **Step 3: Implement models in `blog_generator/models.py`**

Use `models.JSONField(default=list/dict)` for segments/embedding/quiz/mindmap. Add `STATUS_CHOICES` tuple and a `Video.get_status_display` usage in `__str__`.

- [ ] **Step 4: Generate and apply migrations**

Run: `.venv/Scripts/python.exe manage.py makemigrations blog_generator` then `migrate`
Expected: creates `0002_...py` and applies cleanly.

- [ ] **Step 5: Register admin and run tests**

`admin.site.register([Video, TranscriptChunk, Article])`. Run: `.venv/Scripts/python.exe manage.py test blog_generator`
Expected: PASS.

- [ ] **Step 6: Commit**

```bash
git add -A && git commit -m "feat: add Video, TranscriptChunk, and Article models"
```

---

### Task 3: Embeddings, vector store & indexing (offline-safe)

**Files:**
- Create: `blog_generator/services/__init__.py`, `blog_generator/services/embeddings.py`, `blog_generator/services/vectorstore.py`, `blog_generator/services/indexing.py`
- Test: `blog_generator/tests_services.py`

**Interfaces:**
- Consumes: `TranscriptChunk`, `Video` from Task 2.
- Produces:
  - `embeddings.embed_texts(texts: list[str]) -> list[list[float]]`
  - `embeddings.hash_embedding(text: str, dim: int = 384) -> list[float]` (deterministic)
  - `embeddings.cosine_similarity(a: list[float], b: list[float]) -> float`
  - `vectorstore.search(video: Video, query: str, top_k: int = 5) -> list[TranscriptChunk]`
  - `indexing.chunk_text(text: str, chunk_size: int = 1800, overlap: int = 270) -> list[str]`
  - `indexing.index_video(video: Video) -> int` (returns chunk count; deletes stale chunks first)

- [ ] **Step 1: Write failing tests**

```python
class EmbeddingTests(TestCase):
    def test_hash_embedding_deterministic_and_sized(self):
        a = embeddings.hash_embedding("hello world")
        b = embeddings.hash_embedding("hello world")
        self.assertEqual(a, b); self.assertEqual(len(a), 384)

    def test_cosine_similarity_identical_is_one(self):
        v = [1.0, 0.0, 0.0]
        self.assertAlmostEqual(embeddings.cosine_similarity(v, v), 1.0)

class IndexingTests(TestCase):
    def test_chunk_text_overlap(self):
        chunks = indexing.chunk_text("a" * 100, chunk_size=40, overlap=10)
        self.assertTrue(all(len(c) <= 40 for c in chunks))
        self.assertGreater(len(chunks), 1)

    def test_short_text_single_chunk(self):
        self.assertEqual(len(indexing.chunk_text("short", chunk_size=40)), 1)

class VectorStoreTests(TestCase):
    def test_search_returns_chunks(self):
        u = User.objects.create_user("a", password="x")
        v = Video.objects.create(user=u, youtube_link="https://youtu.be/abc", transcript="the moon is bright tonight")
        indexing.index_video(v)
        hits = vectorstore.search(v, "moon")
        self.assertTrue(hits)
        self.assertEqual(hits[0].video_id, v.id)
```

- [ ] **Step 2: Run to verify failure**

Run: `.venv/Scripts/python.exe manage.py test blog_generator.tests_services`
Expected: imports fail (modules missing).

- [ ] **Step 3: Implement the three service modules**

`embeddings.py`: `hash_embedding` uses a fixed-seed hash (e.g., `hashlib.blake2b` digest expanded to `dim`, normalized); `embed_texts` tries Ollama `/api/embeddings` via `requests` and falls back to `hash_embedding`. `indexing.py`: slide window with overlap; on index, delete existing `video.chunks`, chunk transcript, embed, bulk create. `vectorstore.py`: embed query, cosine vs each chunk, top-k sorted descending.

- [ ] **Step 4: Run tests**

Run: `.venv/Scripts/python.exe manage.py test blog_generator.tests_services`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add -A && git commit -m "feat: add embeddings, chunk indexing, and vector search"
```

---

### Task 4: AI client & RAG service (offline-safe)

**Files:**
- Create: `blog_generator/services/ai.py`, `blog_generator/services/rag.py`
- Test: `blog_generator/tests_rag.py`

**Interfaces:**
- Consumes: `vectorstore.search`, `embeddings`, `Video`, `TranscriptChunk` from Task 3.
- Produces:
  - `ai.OllamaClient.generate(prompt: str, system: str | None = None, model: str | None = None) -> str` (raises `AIServiceUnavailable` when host is down)
  - `ai.OllamaClient.is_available() -> bool`
  - `rag.ask(video: Video, question: str, top_k: int = 5) -> dict` → `{"answer": str, "sources": [{"index", "start", "end", "text"}]}`
  - `rag.summarize(video: Video) -> str`
  - `rag.generate_quiz(video: Video, num_questions: int = 5) -> dict` → `{"questions": [{"question", "options", "answer", "explanation"}]}`
  - `rag.generate_mindmap(video: Video) -> dict` → `{"nodes": [{"id", "label"}], "edges": [{"source", "target"}]}`

- [ ] **Step 1: Write failing tests (fallback paths)**

```python
class RagTests(TestCase):
    def setUp(self):
        u = User.objects.create_user("a", password="x")
        self.v = Video.objects.create(user=u, youtube_link="https://youtu.be/abc",
            transcript="Photosynthesis converts sunlight into energy. Chlorophyll absorbs light. Plants release oxygen.")
        indexing.index_video(self.v)

    def test_ask_returns_answer_and_sources(self):
        out = rag.ask(self.v, "What does chlorophyll do?")
        self.assertIn("answer", out); self.assertIn("sources", out)
        self.assertTrue(out["sources"])

    def test_quiz_structure(self):
        q = rag.generate_quiz(self.v, num_questions=3)
        self.assertEqual(len(q["questions"]), 3)
        for item in q["questions"]:
            self.assertIn("options", item); self.assertIn("answer", item)

    def test_mindmap_structure(self):
        m = rag.generate_mindmap(self.v)
        self.assertIn("nodes", m); self.assertIn("edges", m)

    def test_summarize_nonempty(self):
        self.assertTrue(rag.summarize(self.v).strip())
```

- [ ] **Step 2: Run to verify failure**

Run: `.venv/Scripts/python.exe manage.py test blog_generator.tests_rag`
Expected: import failures.

- [ ] **Step 3: Implement `ai.py` and `rag.py`**

`ai.py`: requests-based `/api/generate` and `/api/embeddings`; `AIServiceUnavailable(Exception)` raised on connection errors. `rag.py`: `ask` retrieves top-k chunks, builds a grounded prompt (system: answer only from context, cite sources), calls Ollama; on `AIServiceUnavailable`, produce a deterministic extractive answer from the top chunk. `summarize`, `generate_quiz`, `generate_mindmap` similarly call Ollama with JSON-output prompts and fall back to deterministic extraction (leading sentences for summary; keyword sentences for quiz; root + 2-level keyword tree for mindmap).

- [ ] **Step 4: Run tests**

Run: `.venv/Scripts/python.exe manage.py test blog_generator.tests_rag`
Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add -A && git commit -m "feat: add grounded RAG, summarization, quiz, and mindmap services"
```

---

### Task 5: Media & transcription services

**Files:**
- Create: `blog_generator/services/media.py`, `blog_generator/services/transcription.py`
- Test: `blog_generator/tests_media.py`

**Interfaces:**
- Produces:
  - `media.get_video_info(url: str) -> dict` → `{"title", "video_id", "duration", "thumbnail_url"}` (raises `MediaError` on bad URL)
  - `media.extract_audio(url: str, video_id: str) -> str` (audio path)
  - `transcription.transcribe_audio(path: str) -> dict` → `{"text", "segments": [{"start", "end", "text"}]}` (raises `TranscriptionError` with clear message when `ASSEMBLYAI_API_KEY` missing)

- [ ] **Step 1: Write failing tests (no network)**

```python
class MediaTests(TestCase):
    def test_missing_key_raises_clear_error(self):
        with self.assertRaises(transcription.TranscriptionError):
            transcription.transcribe_audio("nope.mp3")

    def test_bad_url_raises_media_error(self):
        with self.assertRaises(media.MediaError):
            media.get_video_info("not a url")
```

- [ ] **Step 2: Run to verify failure**

Expected: import failures.

- [ ] **Step 3: Implement `media.py` and `transcription.py`**

`media.py`: validate URL, `yt_dlp.YoutubeDL({'quiet': True, 'ffmpeg_location': settings.FFMPEG_PATH or None})` for info and bestaudio download; wrap errors as `MediaError`. `transcription.py`: read `settings.ASSEMBLYAI_API_KEY`, raise `TranscriptionError("ASSEMBLYAI_API_KEY is not set...")` when empty; else `assemblyai` transcribe and map segments.

- [ ] **Step 4: Run tests**

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add -A && git commit -m "feat: add media extraction and transcription services"
```

---

### Task 6: Ingest pipeline & background jobs

**Files:**
- Create: `blog_generator/services/pipeline.py`, `blog_generator/services/jobs.py`
- Test: `blog_generator/tests_pipeline.py`

**Interfaces:**
- Consumes: `media`, `transcription`, `indexing`, `rag`, `ai`, `Video`, `Article` from Tasks 2–5.
- Produces:
  - `pipeline.run_ingest(video_id: int) -> None` (sets `Video.status` through each stage; on failure sets `failed` + `error_message`; on success creates/updates `Article` with content + summary)
  - `pipeline.generate_article(video: Video) -> str` (markdown)
  - `jobs.start_ingest(video_id: int) -> None` (daemon thread via `ThreadPoolExecutor(max_workers=2)`)

- [ ] **Step 1: Write failing test (mock services)**

```python
@patch("blog_generator.services.pipeline.media")
@patch("blog_generator.services.pipeline.transcription")
def test_run_ingest_sets_completed(self, tr, md):
    u = User.objects.create_user("a", password="x")
    v = Video.objects.create(user=u, youtube_link="https://youtu.be/abc")
    md.get_video_info.return_value = {"title": "T", "video_id": "abc", "duration": 60.0, "thumbnail_url": ""}
    md.extract_audio.return_value = "x.mp3"
    tr.transcribe_audio.return_value = {"text": "The sun is bright. It warms the earth.", "segments": []}
    pipeline.run_ingest(v.id)
    v.refresh_from_db()
    self.assertEqual(v.status, "completed")
    self.assertTrue(v.article.content)
    self.assertGreater(v.chunks.count(), 0)
```

- [ ] **Step 2: Run to verify failure**

Expected: `pipeline`/`jobs` modules missing.

- [ ] **Step 3: Implement `pipeline.py` and `jobs.py`**

`pipeline.run_ingest`: set `downloading` → `media.get_video_info` + `media.extract_audio` → `transcribing` → `transcription.transcribe_audio` → `indexing` (`indexing.index_video`) → `generating` (`generate_article` + `rag.summarize`) → `completed`, creating `Article`. `except` sets `failed` and `error_message`. `jobs.start_ingest` submits to the executor.

- [ ] **Step 4: Run tests**

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add -A && git commit -m "feat: add ingest pipeline and background job runner"
```

---

### Task 7: JSON API endpoints

**Files:**
- Create: `blog_generator/api.py`
- Modify: `blog_generator/urls.py`
- Test: `blog_generator/tests_api.py`

**Interfaces:**
- Produces endpoints (all `@login_required`, JSON, owner-scoped, 404 for non-owner): `POST /api/videos/`, `GET /api/videos/`, `GET /api/videos/<pk>/`, `GET /api/videos/<pk>/status/`, `DELETE /api/videos/<pk>/`, `PATCH /api/articles/<pk>/`, `POST /api/videos/<pk>/ask/`, `POST /api/videos/<pk>/summarize/`, `POST /api/videos/<pk>/quiz/`, `POST /api/videos/<pk>/mindmap/`, `GET /api/search/?q=`.

- [ ] **Step 1: Write failing tests**

```python
class ApiTests(TestCase):
    def setUp(self):
        self.u = User.objects.create_user("a", password="x")
        self.client.force_login(self.u)

    def test_create_video_requires_link(self):
        r = self.client.post("/api/videos/", data="{}", content_type="application/json")
        self.assertEqual(r.status_code, 400)

    def test_anon_gets_redirect(self):
        self.client.logout()
        r = self.client.get("/api/videos/")
        self.assertEqual(r.status_code, 302)

    def test_non_owner_404(self):
        v = Video.objects.create(user=self.u, youtube_link="https://youtu.be/abc", transcript="hello world")
        other = User.objects.create_user("b", password="x")
        self.client.force_login(other)
        r = self.client.get(f"/api/videos/{v.id}/")
        self.assertEqual(r.status_code, 404)
```

- [ ] **Step 2: Run to verify failure**

Expected: URLs/views missing (404/500).

- [ ] **Step 3: Implement `api.py` and wire `urls.py`**

JSON parse helpers + CSRF exempt on POST/PATCH/DELETE mutation endpoints (session auth). `POST /api/videos/` validates URL, creates `Video(status=queued)`, calls `jobs.start_ingest(video.id)`, returns `{id, status}`. `ask/summarize/quiz/mindmap` call the corresponding `rag` functions and return their dicts. `search` loops the user's indexed videos via `vectorstore.search` and aggregates top hits.

- [ ] **Step 4: Run tests**

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add -A && git commit -m "feat: add REST JSON endpoints for videos, articles, and RAG"
```

---

### Task 8: Auth views & base template / design tokens

**Files:**
- Create: `templates/base.html`, `static/css/app.css`
- Modify: `blog_generator/views.py` (auth + page views), `templates/login.html`, `templates/signup.html`
- Test: `blog_generator/tests_views.py`

**Interfaces:**
- Produces: `views.user_login`, `views.user_signup`, `views.user_logout` (cleaned up), `views.dashboard` (`GET /`), `views.workspace` (`GET /video/<pk>/`, owner-scoped). Base template exposes `{% block content %}` and a navbar.

- [ ] **Step 1: Write failing tests**

```python
class ViewTests(TestCase):
    def test_dashboard_requires_login(self):
        r = self.client.get("/")
        self.assertEqual(r.status_code, 302)

    def test_workspace_renders_owned_video(self):
        u = User.objects.create_user("a", password="x")
        self.client.force_login(u)
        v = Video.objects.create(user=u, youtube_link="https://youtu.be/abc")
        r = self.client.get(f"/video/{v.id}/")
        self.assertEqual(r.status_code, 200)
```

- [ ] **Step 2: Run to verify failure**

Expected: `/video/<pk>/` and `dashboard` route missing.

- [ ] **Step 3: Implement views, base template, CSS tokens**

Create `base.html` with navbar and `{% block content %}`. Write `app.css` with the editorial design tokens (ink `#1a1512`, burgundy `#6b1f2a`, paper `#faf6ef`, rose accent, serif display `Georgia`/`'Iowan Old Style'` + sans body). Convert login/signup to extend base.

- [ ] **Step 4: Run tests**

Expected: PASS.

- [ ] **Step 5: Commit**

```bash
git add -A && git commit -m "feat: add auth views, base template, and design tokens"
```

---

### Task 9: Dashboard & workspace (Article / Search / Summary)

**Files:**
- Create: `templates/dashboard.html`, `templates/workspace.html`, `static/js/dashboard.js`, `static/js/workspace.js`
- Modify: `blog_generator/views.py`

**Interfaces:**
- Consumes: endpoints from Task 7.
- Produces: dashboard with URL form + status polling + saved list; workspace with tabs Article (view/edit/save Markdown + download `.md`), Search, Summary.

- [ ] **Step 1: Build dashboard template + JS**

URL form POSTs `/api/videos/`, then polls `/api/videos/<id>/status/` every 2s until terminal state; list renders saved videos linking to `/video/<pk>/`.

- [ ] **Step 2: Build workspace template + JS (article/search/summary tabs)**

Article tab loads `/api/videos/<pk>/`, renders Markdown (small client renderer), edit/save via `PATCH /api/articles/<pk>/`, download `.md`. Search tab calls `/api/search/?q=` and lists hits with video titles. Summary tab calls `/summarize/` and shows text.

- [ ] **Step 3: Manual smoke check**

Run `.venv/Scripts/python.exe manage.py runserver`, confirm pages load (no JS errors) for a seeded video.

- [ ] **Step 4: Commit**

```bash
git add -A && git commit -m "feat: add dashboard and article/search/summary workspace tabs"
```

---

### Task 10: Ask, Quiz & Mind Map UI

**Files:**
- Modify: `templates/workspace.html`, `static/js/workspace.js`, `static/css/app.css`

**Interfaces:**
- Consumes: `/ask`, `/quiz`, `/mindmap` endpoints from Task 7.

- [ ] **Step 1: Build Ask tab**

Chat input posts `/ask/`; render answer + collapsible source citations (timestamps/text).

- [ ] **Step 2: Build Quiz tab**

Load `/quiz/`; render one question at a time, select an option, reveal correct/incorrect + explanation, score at end.

- [ ] **Step 3: Build Mind Map tab**

Load `/mindmap/`; render an interactive SVG tree (radial/tree layout, pan/zoom with wheel + drag, node hover).

- [ ] **Step 4: Commit**

```bash
git add -A && git commit -m "feat: add ask, quiz, and interactive mind map UI"
```

---

### Task 11: Docs, README, final verification

**Files:**
- Modify: `README.md`, `.gitignore`, `WEB_DEMO.md`

- [ ] **Step 1: Rewrite `README.md`**

Document the full feature set, prerequisites (Python, FFmpeg, Ollama + `ollama pull nomic-embed-text` + `llama3`, AssemblyAI key), setup, env vars, usage, architecture, and API table.

- [ ] **Step 2: Update `.gitignore`**

Add `.venv/`, `.env`, `media/`, `db.sqlite3`, `__pycache__/`, `*.pyc`.

- [ ] **Step 3: Run the full suite**

Run: `.venv/Scripts/python.exe manage.py test`
Expected: all tests pass, no external services.

- [ ] **Step 4: Commit**

```bash
git add -A && git commit -m "docs: document full platform and finalize ignore rules"
```
