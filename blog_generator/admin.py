from django.contrib import admin

from .models import Article, TranscriptChunk, Video


@admin.register(Video)
class VideoAdmin(admin.ModelAdmin):
    list_display = ('id', 'youtube_title', 'user', 'status', 'created_at')
    list_filter = ('status',)
    search_fields = ('youtube_title', 'youtube_link', 'transcript')


@admin.register(TranscriptChunk)
class TranscriptChunkAdmin(admin.ModelAdmin):
    list_display = ('id', 'video', 'index', 'start', 'end')
    list_filter = ('video',)


@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    list_display = ('id', 'title', 'user', 'created_at')
    search_fields = ('title', 'content')
