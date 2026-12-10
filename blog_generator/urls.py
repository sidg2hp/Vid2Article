from django.urls import path

from . import api, views

urlpatterns = [
    # Pages
    path('', views.index, name='dashboard'),
    path('video/<int:pk>/', views.workspace, name='workspace'),
    path('login', views.user_login, name='login'),
    path('signup', views.user_signup, name='signup'),
    path('logout', views.user_logout, name='logout'),

    # API
    path('api/videos/', api.videos_collection, name='api-videos'),
    path('api/videos/<int:pk>/', api.video_item, name='api-video'),
    path('api/videos/<int:pk>/status/', api.video_status, name='api-video-status'),
    path('api/videos/<int:pk>/ask/', api.video_ask, name='api-video-ask'),
    path('api/videos/<int:pk>/summarize/', api.video_summarize, name='api-video-summarize'),
    path('api/videos/<int:pk>/quiz/', api.video_quiz, name='api-video-quiz'),
    path('api/videos/<int:pk>/mindmap/', api.video_mindmap, name='api-video-mindmap'),
    path('api/articles/<int:pk>/', api.article_item, name='api-article'),
    path('api/search/', api.search, name='api-search'),
]
