from django.conf import settings
from django.db import models


class Video(models.Model):
    """A source YouTube video and the transcript extracted from it."""

    class Status(models.TextChoices):
        QUEUED = 'queued', 'Queued'
        DOWNLOADING = 'downloading', 'Downloading audio'
        TRANSCRIBING = 'transcribing', 'Transcribing'
        INDEXING = 'indexing', 'Indexing transcript'
        GENERATING = 'generating', 'Generating article'
        COMPLETED = 'completed', 'Completed'
        FAILED = 'failed', 'Failed'

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='videos',
    )
    youtube_link = models.URLField(max_length=1000)
    youtube_title = models.CharField(max_length=500, blank=True, default='')
    video_id = models.CharField(max_length=64, blank=True, default='')
    duration = models.FloatField(null=True, blank=True)
    thumbnail_url = models.URLField(max_length=1000, blank=True, default='')
    transcript = models.TextField(blank=True, default='')
    transcript_segments = models.JSONField(default=list, blank=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.QUEUED,
    )
    error_message = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.youtube_title or self.youtube_link

    @property
    def is_ready(self):
        return self.status == self.Status.COMPLETED


class TranscriptChunk(models.Model):
    """An indexed slice of a video transcript, with its embedding vector."""

    video = models.ForeignKey(
        Video,
        on_delete=models.CASCADE,
        related_name='chunks',
    )
    index = models.PositiveIntegerField()
    text = models.TextField()
    start = models.FloatField(null=True, blank=True)
    end = models.FloatField(null=True, blank=True)
    embedding = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ['index']
        constraints = [
            models.UniqueConstraint(
                fields=['video', 'index'],
                name='unique_video_chunk_index',
            ),
        ]

    def __str__(self):
        return f'{self.video_id} #{self.index}'


class Article(models.Model):
    """A generated long-form article plus its derived AI artifacts."""

    video = models.OneToOneField(
        Video,
        on_delete=models.CASCADE,
        related_name='article',
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='articles',
    )
    title = models.CharField(max_length=500, blank=True, default='')
    content = models.TextField(blank=True, default='')
    summary = models.TextField(blank=True, default='')
    quiz = models.JSONField(default=dict, blank=True)
    mindmap = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return self.title or f'Article for video {self.video_id}'
