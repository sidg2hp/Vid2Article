from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.csrf import ensure_csrf_cookie

from .models import Video


@login_required
@ensure_csrf_cookie
def index(request):
    """Dashboard: ingest a new video and browse saved content."""
    videos = Video.objects.filter(user=request.user).select_related('article')
    return render(request, 'dashboard.html', {'videos': videos})


@login_required
@ensure_csrf_cookie
def workspace(request, pk):
    """Per-video workspace with the article and RAG tools."""
    video = get_object_or_404(Video, pk=pk, user=request.user)
    article = getattr(video, 'article', None)
    return render(
        request,
        'workspace.html',
        {
            'video': video,
            'article': article,
            'chunk_count': video.chunks.count(),
        },
    )


def user_login(request):
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect('dashboard')
        return render(
            request,
            'login.html',
            {'error_message': 'Invalid username or password'},
        )
    return render(request, 'login.html')


def user_signup(request):
    if request.method == 'POST':
        username = request.POST.get('username', '').strip()
        email = request.POST.get('email', '').strip()
        password = request.POST.get('password', '')
        repeat_password = request.POST.get('repeatPassword', '')

        if password != repeat_password:
            return render(
                request,
                'signup.html',
                {'error_message': 'Passwords do not match'},
            )
        if User.objects.filter(username=username).exists():
            return render(
                request,
                'signup.html',
                {'error_message': 'That username is already taken'},
            )
        try:
            user = User.objects.create_user(username, email, password)
        except Exception:
            return render(
                request,
                'signup.html',
                {'error_message': 'Error creating account'},
            )
        login(request, user)
        return redirect('dashboard')
    return render(request, 'signup.html')


def user_logout(request):
    logout(request)
    return redirect('login')
