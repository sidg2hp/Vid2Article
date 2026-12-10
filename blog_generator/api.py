"""JSON endpoints for videos, articles, and grounded AI features.

All endpoints are session-authenticated and scoped to the requesting user.
"""

import json

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from .models import Article, TranscriptChunk, Video
from .services import jobs, media, rag, vectorstore


def _parse_json(request):
    try:
        return json.loads(request.body or b"{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None


def _video_for_user(request, pk):
    return get_object_or_404(Video, pk=pk, user=request.user)


def _video_payload(video):
    return {
        "id": video.id,
        "title": video.youtube_title,
        "youtube_link": video.youtube_link,
        "video_id": video.video_id,
        "status": video.status,
        "status_display": video.get_status_display(),
        "thumbnail_url": video.thumbnail_url,
        "duration": video.duration,
        "error_message": video.error_message,
        "has_article": hasattr(video, "article"),
        "created_at": video.created_at.isoformat() if video.created_at else None,
    }


def _article_payload(article):
    if article is None:
        return None
    return {
        "id": article.id,
        "title": article.title,
        "content": article.content,
        "summary": article.summary,
        "quiz": article.quiz,
        "mindmap": article.mindmap,
        "updated_at": article.updated_at.isoformat() if article.updated_at else None,
    }


@login_required
@require_http_methods(["GET", "POST"])
def videos_collection(request):
    if request.method == "GET":
        videos = Video.objects.filter(user=request.user).select_related("article")
        return JsonResponse({"videos": [_video_payload(video) for video in videos]})

    data = _parse_json(request)
    if data is None:
        return JsonResponse({"error": "Invalid JSON body"}, status=400)

    link = (data.get("link") or data.get("url") or "").strip()
    if not link:
        return JsonResponse({"error": "A YouTube link is required"}, status=400)
    if not media.is_valid_youtube_url(link):
        return JsonResponse({"error": "Please enter a valid YouTube URL"}, status=400)

    video = Video.objects.create(
        user=request.user,
        youtube_link=link,
        status=Video.Status.QUEUED,
    )
    jobs.start_ingest(video.id)
    return JsonResponse({"id": video.id, "status": video.status}, status=201)


@login_required
@require_http_methods(["GET", "DELETE"])
def video_item(request, pk):
    video = _video_for_user(request, pk)
    if request.method == "DELETE":
        video.delete()
        return JsonResponse({"deleted": True})

    article = getattr(video, "article", None)
    return JsonResponse(
        {
            **_video_payload(video),
            "transcript": video.transcript,
            "chunk_count": video.chunks.count(),
            "article": _article_payload(article),
        }
    )


@login_required
@require_GET
def video_status(request, pk):
    video = _video_for_user(request, pk)
    return JsonResponse(
        {
            "id": video.id,
            "status": video.status,
            "status_display": video.get_status_display(),
            "error_message": video.error_message,
            "has_article": hasattr(video, "article"),
        }
    )


@login_required
@require_http_methods(["PATCH"])
def article_item(request, pk):
    article = get_object_or_404(Article, pk=pk, user=request.user)
    data = _parse_json(request)
    if data is None:
        return JsonResponse({"error": "Invalid JSON body"}, status=400)

    if "title" in data:
        article.title = str(data["title"]).strip()[:500]
    if "content" in data:
        article.content = str(data["content"])
    if "summary" in data:
        article.summary = str(data["summary"])
    article.save()
    return JsonResponse({"article": _article_payload(article)})


@login_required
@require_POST
def video_ask(request, pk):
    video = _video_for_user(request, pk)
    data = _parse_json(request) or {}
    question = (data.get("question") or "").strip()
    if not question:
        return JsonResponse({"error": "A question is required"}, status=400)
    if not video.transcript:
        return JsonResponse(
            {"error": "This video has no transcript to search yet"},
            status=400,
        )
    return JsonResponse(rag.ask(video, question))


@login_required
@require_POST
def video_summarize(request, pk):
    video = _video_for_user(request, pk)
    summary = rag.summarize(video)
    article = getattr(video, "article", None)
    if article is not None:
        article.summary = summary
        article.save(update_fields=["summary", "updated_at"])
    return JsonResponse({"summary": summary})


@login_required
@require_POST
def video_quiz(request, pk):
    video = _video_for_user(request, pk)
    data = _parse_json(request) or {}
    try:
        num_questions = int(data.get("num_questions") or 5)
    except (TypeError, ValueError):
        num_questions = 5
    num_questions = max(1, min(num_questions, 10))

    quiz = rag.generate_quiz(video, num_questions=num_questions)
    article = getattr(video, "article", None)
    if article is not None:
        article.quiz = quiz
        article.save(update_fields=["quiz", "updated_at"])
    return JsonResponse({"quiz": quiz})


@login_required
@require_POST
def video_mindmap(request, pk):
    video = _video_for_user(request, pk)
    mindmap = rag.generate_mindmap(video)
    article = getattr(video, "article", None)
    if article is not None:
        article.mindmap = mindmap
        article.save(update_fields=["mindmap", "updated_at"])
    return JsonResponse({"mindmap": mindmap})


@login_required
@require_GET
def search(request):
    query = (request.GET.get("q") or "").strip()
    if not query:
        return JsonResponse({"query": "", "results": []})

    chunks = (
        TranscriptChunk.objects.filter(
            video__user=request.user,
            video__status=Video.Status.COMPLETED,
        )
        .select_related("video")
        .order_by("video_id", "index")
    )
    ranked = vectorstore.rank_chunks(chunks, query, top_k=20)
    results = [
        {
            "video_id": chunk.video_id,
            "video_title": chunk.video.youtube_title,
            "chunk_index": chunk.index,
            "text": chunk.text,
            "start": chunk.start,
            "end": chunk.end,
            "score": round(score, 4),
        }
        for score, chunk in ranked
    ]
    return JsonResponse({"query": query, "results": results})
