# Vid2Article

Turn a YouTube video into a **source-grounded long-form article** — then
interrogate the transcript with retrieval-augmented generation (RAG).

Vid2Article ingests a YouTube link, extracts and transcribes the audio, indexes
every passage of the transcript, and drafts a Markdown article. From the
workspace you can ask questions that cite the transcript, search across every
indexed video, summarise, take an interactive quiz, and explore a pan/zoom mind
map. Every AI answer is grounded in retrieved transcript chunks.

Built with **Django, AssemblyAI, Ollama, FFmpeg, and yt-dlp**.

---

## Features

- **YouTube ingestion** — yt-dlp metadata + best-audio download, FFmpeg conversion.
- **Transcription** — AssemblyAI transcription with timed segments.
- **Transcript indexing** — overlapping chunks embedded and persisted per video.
- **Long-form article generation** — Ollama writes a structured Markdown article.
- **Grounded RAG Q&A** — answers cite the exact transcript passages they used.
- **Semantic / hybrid search** — search across every indexed transcript.
- **Summarisation** — concise transcript summary.
- **Quiz generation** — interactive multiple-choice quiz with scoring.
- **Interactive mind map** — SVG tree you can pan and zoom.
- **Background pipeline** — ingest runs on a worker thread; the UI polls status.
- **Auth + CRUD** — sign up / sign in, edit articles, delete videos, per-user data.
- **Degrades gracefully** — works offline with deterministic fallbacks when
  Ollama is unavailable.

## Tech stack

| Layer | Choice |
| --- | --- |
| Backend | Django 5.2 (SQLite) |
| Media | yt-dlp + FFmpeg |
| Transcription | AssemblyAI |
| AI inference / embeddings | Ollama (HTTP API) |
| Retrieval | numpy cosine similarity + lexical overlap |
| Frontend | Django templates, vanilla JS, custom CSS |
| Tests | Django `TestCase` (no external services required) |

## Prerequisites

- Python 3.10+ (3.12 recommended)
- [FFmpeg](https://ffmpeg.org/) on `PATH` (or set `FFMPEG_PATH`)
- [Ollama](https://ollama.com/) running locally, with models pulled:

```bash
ollama pull llama3
ollama pull nomic-embed-text
```

- An [AssemblyAI](https://www.assemblyai.com/) API key

## Setup

```bash
git clone <your-fork-url> vid2article
cd vid2article

python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate

pip install -r requirements.txt
cp .env.example .env        # Windows: copy .env.example .env
# edit .env and set ASSEMBLYAI_API_KEY

python manage.py migrate
python manage.py runserver
```

Open <http://127.0.0.1:8000>, create an account, and paste a YouTube link.

## Environment variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `DJANGO_SECRET_KEY` | dev key | Django secret (set in production). |
| `DJANGO_DEBUG` | `True` | Debug mode. |
| `DJANGO_ALLOWED_HOSTS` | `localhost,127.0.0.1` | Comma-separated allowed hosts. |
| `ASSEMBLYAI_API_KEY` | — | Required for real transcription. |
| `OLLAMA_ENABLED` | `True` | Set `False` to force deterministic fallbacks. |
| `OLLAMA_HOST` | `http://localhost:11434` | Ollama server URL. |
| `OLLAMA_MODEL` | `llama3` | Generation model. |
| `OLLAMA_EMBED_MODEL` | `nomic-embed-text` | Embedding model. |
| `FFMPEG_PATH` | — | Optional explicit ffmpeg binary. |

## Usage

1. **Create an account** at `/signup`.
2. **Paste a YouTube link** on the dashboard and click **Generate**. The pipeline
   runs in the background: downloading → transcribing → indexing → generating.
3. **Open the workspace** when the article is ready.
4. Use the tabs:
   - **Article** — read, edit, save, and download the Markdown article.
   - **Ask** — ask questions; answers cite transcript passages.
   - **Search** — hybrid search across all your indexed transcripts.
   - **Summary** — generate/refresh a transcript summary.
   - **Quiz** — take a generated multiple-choice quiz.
   - **Mind Map** — explore an interactive SVG map of the ideas.

## How it works

```
YouTube URL
   │
   ▼
yt-dlp ──► audio (mp3 via FFmpeg)
   │
   ▼
AssemblyAI ──► transcript + timed segments
   │
   ▼
chunker (1,800 chars, 15% overlap) ──► embeddings ──► TranscriptChunk rows
   │
   ├──► Ollama ──► long-form Markdown article
   │
   └──► RAG (top-k retrieval) ──► grounded Q&A / summary / quiz / mind map
```

- Embeddings come from Ollama's `/api/embeddings`; if Ollama is unreachable a
  deterministic hashing embedder is used instead.
- Retrieval blends cosine similarity with lexical overlap, so search still works
  when embeddings are unavailable.
- Each AI feature first calls Ollama with a grounding prompt, then falls back to
  deterministic, transcript-derived output.

## API reference

All endpoints require a signed-in session and are scoped to the current user.

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/api/videos/` | List your videos. |
| `POST` | `/api/videos/` | Submit `{"link": "..."}` and start ingest. |
| `GET` | `/api/videos/<id>/` | Video detail + article + transcript info. |
| `DELETE` | `/api/videos/<id>/` | Delete a video and its data. |
| `GET` | `/api/videos/<id>/status/` | Poll pipeline status. |
| `POST` | `/api/videos/<id>/ask/` | Grounded Q&A `{"question": "..."}`. |
| `POST` | `/api/videos/<id>/summarize/` | Summarise the transcript. |
| `POST` | `/api/videos/<id>/quiz/` | Generate a quiz (`num_questions`). |
| `POST` | `/api/videos/<id>/mindmap/` | Generate a mind map. |
| `PATCH` | `/api/articles/<id>/` | Edit `title` / `content` / `summary`. |
| `GET` | `/api/search/?q=` | Search indexed transcripts. |

## Testing

The suite runs fully offline — no YouTube, AssemblyAI, FFmpeg, or Ollama needed.

```bash
python manage.py test
```

## Project structure

```
vid2art/
├── ai_blog_app/            # Django project (settings, urls)
├── blog_generator/
│   ├── models.py           # Video, TranscriptChunk, Article
│   ├── views.py            # Pages + auth
│   ├── api.py              # JSON endpoints
│   ├── urls.py
│   └── services/
│       ├── media.py        # yt-dlp + FFmpeg
│       ├── transcription.py# AssemblyAI
│       ├── embeddings.py   # Ollama embeddings + fallback
│       ├── indexing.py     # chunk + embed + persist
│       ├── vectorstore.py  # hybrid retrieval
│       ├── ai.py           # Ollama generation client
│       ├── rag.py          # Q&A / summary / quiz / mind map
│       ├── pipeline.py     # ingest orchestration
│       └── jobs.py         # background thread pool
├── templates/              # base, dashboard, workspace, auth
├── static/css/app.css      # design system
├── static/js/              # api, dashboard, workspace
└── web/                    # standalone static demo (Vercel)
```

## License

MIT — see [LICENSE](LICENSE).

## Author

Created by [@sidg2hp](https://github.com/sidg2hp).
