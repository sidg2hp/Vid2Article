# Vid2Article · The editorial room — free web demo

> The `web/` directory is a standalone static demo. The full Django platform
> (YouTube ingest, transcription, transcript-indexed RAG, auth, and CRUD) is
> documented in the main [README](README.md).

Turn a transcript into an inspectable source-linked draft in a distinctive editorial workspace.

The original research/native/backend files are preserved. The browser implementation is in `web/`; Vercel serves that directory with no build dependencies, API keys, database, or paid compute.

Run locally: `python -m http.server 8080 --directory web`. Test the calculation/data boundary with `node --test web/model.test.mjs`.

The public demo accepts pasted transcripts and produces a deterministic extractive outline/draft with paragraph references. It does not transcribe YouTube URLs or call an LLM. The original Django pipeline requires FFmpeg, yt-dlp, AssemblyAI and a local Ollama service. Export Markdown and copy preserve the article locally; no sign-in or server storage is implied.

Design: modernist editorial studio, rich burgundy, rose blocks, serif headlines and a two-column manuscript desk. Responsive layouts, keyboard-operable controls, reduced-motion support, text alternatives for charts, and downloadable outputs are included.
