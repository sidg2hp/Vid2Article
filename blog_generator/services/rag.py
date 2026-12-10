"""Grounded AI features over a video transcript.

Every feature first tries the local Ollama model with a grounding prompt, then
falls back to deterministic, transcript-derived output when the model is not
available. Answers are always tied back to retrieved transcript chunks.
"""

import json
import re

from . import ai, vectorstore

SYSTEM_PROMPT = (
    "You are a precise assistant working from a single video transcript. "
    "Answer using only the provided transcript excerpts. "
    "If the excerpts do not contain the answer, say you cannot find it. "
    "Never invent facts."
)


# ---------------------------------------------------------------------------
# Text helpers
# ---------------------------------------------------------------------------


def _sentences(text):
    text = (text or "").strip()
    if not text:
        return []
    parts = re.split(r"(?<=[.!?])\s+", text)
    return [part.strip() for part in parts if part.strip()]


def _content_words(text):
    """Ordered, de-duplicated list of lowercase content words."""
    seen = []
    for word in re.findall(r"[A-Za-z][A-Za-z'-]+", (text or "")):
        lowered = word.lower()
        if len(lowered) > 3 and lowered not in seen:
            seen.append(lowered)
    return seen


def _context(chunks):
    return "\n\n".join(f"[{chunk.index}] {chunk.text}" for chunk in chunks)


def _extract_json(text):
    """Best-effort extraction of a JSON object/array from model output."""
    if not text:
        return None
    stripped = text.strip()
    try:
        return json.loads(stripped)
    except json.JSONDecodeError:
        pass
    for open_char, close_char in (("{", "}"), ("[", "]")):
        start = stripped.find(open_char)
        end = stripped.rfind(close_char)
        if start != -1 and end > start:
            candidate = stripped[start:end + 1]
            try:
                return json.loads(candidate)
            except json.JSONDecodeError:
                continue
    return None


# ---------------------------------------------------------------------------
# Fallbacks (deterministic, transcript-derived)
# ---------------------------------------------------------------------------


def _fallback_answer(question, chunks):
    if not chunks:
        return (
            "I could not find anything in this video's transcript that answers "
            "that question."
        )
    best = chunks[0]
    sentences = _sentences(best.text)
    question_tokens = {
        word.lower()
        for word in re.findall(r"[A-Za-z][A-Za-z'-]+", question)
        if len(word) > 3
    }
    matching = [
        sentence for sentence in sentences
        if question_tokens & {word.lower() for word in sentence.split()}
    ]
    chosen = matching[:2] if matching else sentences[:2]
    if not chosen:
        chosen = [best.text[:300]]
    return "Based on the transcript: " + " ".join(chosen)


def _fallback_summary(transcript, max_chars=700):
    sentences = _sentences(transcript)
    if not sentences:
        return ""
    return " ".join(sentences[:5])[:max_chars]


def _blank(sentence, word):
    pattern = re.compile(re.escape(word), re.IGNORECASE)
    return pattern.sub("_____", sentence, count=1)


def _fallback_quiz(transcript, num_questions=5):
    sentences = _sentences(transcript)
    if not sentences:
        return {"questions": []}

    words = _content_words(transcript)
    questions = []
    used = set()
    attempt = 0
    limit = max(num_questions * 6, num_questions)

    while len(questions) < num_questions and attempt < limit:
        sentence = sentences[attempt % len(sentences)]
        attempt += 1
        candidates = [
            word for word in words
            if len(word) > 3 and word in sentence.lower()
        ]
        if not candidates:
            continue
        answer = candidates[attempt % len(candidates)]
        key = (sentence, answer)
        if key in used:
            continue

        distractors = [word for word in words if word != answer][:3]
        if len(distractors) < 3:
            continue
        used.add(key)

        options = [answer] + distractors
        rotation = attempt % len(options)
        options = options[rotation:] + options[:rotation]

        questions.append(
            {
                "question": f"Fill in the blank: \u201c{_blank(sentence, answer)}\u201d",
                "options": options,
                "answer": options.index(answer),
                "explanation": f'The transcript says: "{sentence}"',
            }
        )

    return {"questions": questions}


def _fallback_mindmap(title, transcript):
    sentences = _sentences(transcript)
    frequencies = {}
    for word in _content_words(transcript):
        frequencies[word] = frequencies.get(word, 0) + 1

    ranked = sorted(frequencies, key=lambda word: (-frequencies[word], word))
    topics = ranked[:6]

    nodes = [{"id": "root", "label": title or "Video"}]
    edges = []

    for topic_position, topic in enumerate(topics):
        topic_id = f"topic-{topic_position}"
        nodes.append({"id": topic_id, "label": topic.title()})
        edges.append({"source": "root", "target": topic_id})

        related = []
        for sentence in sentences:
            if topic in sentence.lower():
                related = [
                    word for word in _content_words(sentence)
                    if word != topic and word not in topics
                ][:2]
                if related:
                    break
        for child_position, child in enumerate(related):
            child_id = f"{topic_id}-{child_position}"
            nodes.append({"id": child_id, "label": child.title()})
            edges.append({"source": topic_id, "target": child_id})

    return {"nodes": nodes, "edges": edges}


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------


def ask(video, question, top_k=5):
    """Answer ``question`` using retrieved transcript chunks, with citations."""
    question = (question or "").strip()
    chunks = vectorstore.search(video, question, top_k=top_k)
    sources = [
        {
            "index": chunk.index,
            "start": chunk.start,
            "end": chunk.end,
            "text": chunk.text,
        }
        for chunk in chunks
    ]

    if not chunks:
        return {
            "answer": (
                "I could not find anything in this video's transcript that "
                "answers that question."
            ),
            "sources": [],
        }

    prompt = (
        "Transcript excerpts:\n"
        f"{_context(chunks)}\n\n"
        f"Question: {question}\n\n"
        "Answer the question using only the excerpts above. Be concise and "
        "specific, and mention the excerpt numbers you used."
    )
    try:
        answer = ai.client.generate(prompt, system=SYSTEM_PROMPT)
    except ai.AIServiceUnavailable:
        answer = _fallback_answer(question, chunks)

    return {"answer": answer, "sources": sources}


def summarize(video):
    """Return a short prose summary of the transcript."""
    transcript = (video.transcript or "").strip()
    if not transcript:
        return ""
    prompt = (
        "Summarize the following video transcript in about 150 words. "
        "Use only information that appears in the transcript.\n\n"
        f"Transcript:\n{transcript}\n\nSummary:"
    )
    try:
        return ai.client.generate(prompt, system=SYSTEM_PROMPT).strip()
    except ai.AIServiceUnavailable:
        return _fallback_summary(transcript)


def generate_quiz(video, num_questions=5):
    """Return ``{"questions": [{question, options, answer, explanation}]}``."""
    transcript = (video.transcript or "").strip()
    if not transcript:
        return {"questions": []}

    prompt = (
        f"Create {num_questions} multiple-choice questions based on the "
        "transcript below. Return ONLY valid JSON: a list of objects with "
        'keys "question" (string), "options" (array of exactly 4 strings), '
        '"answer" (integer index 0-3 of the correct option), and '
        '"explanation" (string).\n\n'
        f"Transcript:\n{transcript}"
    )
    try:
        raw = ai.client.generate(prompt, system=SYSTEM_PROMPT)
        parsed = _extract_json(raw)
        if isinstance(parsed, dict):
            parsed = parsed.get("questions")
        if isinstance(parsed, list) and parsed:
            cleaned = []
            for item in parsed:
                if not isinstance(item, dict):
                    continue
                options = item.get("options")
                answer = item.get("answer")
                if not isinstance(options, list) or len(options) < 2:
                    continue
                if not isinstance(answer, int) or not 0 <= answer < len(options):
                    continue
                cleaned.append(
                    {
                        "question": str(item.get("question", "")).strip(),
                        "options": [str(option) for option in options],
                        "answer": answer,
                        "explanation": str(item.get("explanation", "")).strip(),
                    }
                )
            if cleaned:
                return {"questions": cleaned[:num_questions]}
    except ai.AIServiceUnavailable:
        pass

    return _fallback_quiz(transcript, num_questions=num_questions)


def generate_mindmap(video):
    """Return ``{"nodes": [...], "edges": [...]}`` for a transcript mind map."""
    transcript = (video.transcript or "").strip()
    title = video.youtube_title or "Video"
    if not transcript:
        return {"nodes": [{"id": "root", "label": title}], "edges": []}

    prompt = (
        "Create a mind map of the transcript below as JSON with the shape "
        '{"nodes": [{"id": string, "label": string}], '
        '"edges": [{"source": id, "target": id}]}. '
        'The first node must be the root with id "root". '
        "Use only ideas from the transcript. Return ONLY JSON.\n\n"
        f"Transcript:\n{transcript}"
    )
    try:
        parsed = _extract_json(ai.client.generate(prompt, system=SYSTEM_PROMPT))
        if (
            isinstance(parsed, dict)
            and isinstance(parsed.get("nodes"), list)
            and parsed["nodes"]
            and isinstance(parsed.get("edges"), list)
        ):
            return parsed
    except ai.AIServiceUnavailable:
        pass

    return _fallback_mindmap(title, transcript)
