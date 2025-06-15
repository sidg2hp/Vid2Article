from django.contrib.auth.models import User
from django.contrib.auth import authenticate, login, logout
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.views.decorators.csrf import csrf_exempt
from django.http import JsonResponse
from django.conf import settings
import json
import yt_dlp
import os
import assemblyai as aai
import ollama
import logging
from .models import BlogPost
import requests
from dotenv import load_dotenv
import os

load_dotenv()

# Set up logging
logger = logging.getLogger(__name__)


# Create your views here.
@login_required
def index(request):
    return render(request, 'index.html')

@csrf_exempt
def generate_blog(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            yt_link = data.get('link')
            if not yt_link:
                return JsonResponse({'error': 'YouTube link is required'}, status=400)
        except (KeyError, json.JSONDecodeError) as e:
            logger.error(f"Error parsing request data: {str(e)}")
            return JsonResponse({'error': 'Invalid data sent'}, status=400)

        # get yt title
        try:
            title = yt_title(yt_link)
            if not title:
                return JsonResponse({'error': "Could not fetch YouTube title"}, status=400)
        except Exception as e:
            logger.error(f"Error getting YouTube title: {str(e)}")
            return JsonResponse({'error': "Failed to get YouTube title"}, status=500)

        # get transcript
        try:
            transcription = get_transcription(yt_link)
            if not transcription:
                return JsonResponse({'error': "Failed to get transcript"}, status=500)
        except Exception as e:
            logger.error(f"Error getting transcription: {str(e)}")
            return JsonResponse({'error': "Failed to get transcript"}, status=500)

        # use Ollama to generate the blog
        try:
            blog_content = generate_blog_from_transcription(transcription)
            if not blog_content:
                return JsonResponse({'error': "Failed to generate blog article. Please make sure Ollama is running."}, status=500)
        except Exception as e:
            logger.error(f"Error generating blog: {str(e)}")
            return JsonResponse({'error': "Failed to generate blog article"}, status=500)

        # save blog article to database
        try:
            new_blog_article = BlogPost.objects.create(
                user=request.user,
                youtube_title=title,
                youtube_link=yt_link,
                generated_content=blog_content,
            )
            new_blog_article.save()
        except Exception as e:
            logger.error(f"Error saving blog article: {str(e)}")
            return JsonResponse({'error': "Failed to save blog article"}, status=500)

        # return blog article as a response
        return JsonResponse({
            'status': 'success',
            'content': blog_content,
            'title': title,
            'youtube_link': yt_link
        })
    else:
        return JsonResponse({'error': 'Invalid request method'}, status=405)

def yt_title(link):
    try:
        with yt_dlp.YoutubeDL({'quiet': True, 'no_warnings': True}) as ydl:
            logger.info(f"Attempting to get title from: {link}")
            info = ydl.extract_info(link, download=False)
            title = info.get('title', 'Unknown Title')
            logger.info(f"Successfully got title: {title}")
            return title
    except Exception as e:
        logger.error(f"Error in yt_title: {str(e)}", exc_info=True)
        # Fallback: Return a generic title and log the error
        return "YouTube Video (Title Extraction Failed)"

def download_audio(link):
    try:
        # Create media directory if it doesn't exist
        os.makedirs(settings.MEDIA_ROOT, exist_ok=True)
        
        ydl_opts = {
            'format': 'bestaudio[ext=m4a]',  # Use m4a format which is more reliable
            'outtmpl': os.path.join(settings.MEDIA_ROOT, '%(title)s.%(ext)s'),
            'quiet': True,
            'no_warnings': True,
            'postprocessors': [],
            'verbose': True,  # Enable verbose logging
            'ffmpeg_location': 'C:\\Users\\SIDDHARTHA\\AppData\\Local\\Microsoft\\WinGet\\Packages\\Gyan.FFmpeg_Microsoft.Winget_Microsoft.Winget.Source_8wekyb3d8bbwe\\ffmpeg-7.1.1-full_build\\bin\\ffmpeg.exe'  # Add explicit FFmpeg path
        }
        
        logger.info(f"Attempting to download audio from: {link}")
        logger.info(f"Media directory: {settings.MEDIA_ROOT}")
        
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            info = ydl.extract_info(link, download=True)
            logger.info(f"Download completed. Info: {info}")
            
            # Get the actual filename that was downloaded
            downloaded_file = ydl.prepare_filename(info)
            logger.info(f"Downloaded file path: {downloaded_file}")
            
            if os.path.exists(downloaded_file):
                logger.info(f"Successfully downloaded audio to: {downloaded_file}")
                return downloaded_file
            else:
                logger.error(f"File not found at expected path: {downloaded_file}")
                # List files in media directory to help debug
                logger.info(f"Files in media directory: {os.listdir(settings.MEDIA_ROOT)}")
                raise Exception("Audio file was not created after download")
                
    except Exception as e:
        logger.error(f"Error in download_audio: {str(e)}", exc_info=True)
        raise Exception(f"Could not download audio. Details: {str(e)}")

def get_transcription(link):
    audio_file = download_audio(link)
    aai.settings.api_key = os.getenv("AAI_API_KEY")

    transcriber = aai.Transcriber()
    transcript = transcriber.transcribe(audio_file)

    return transcript.text

def generate_blog_from_transcription(transcription):
    try:
        prompt = f"""Based on the following transcript from a YouTube video, write a comprehensive blog article. 
        Write it based on the transcript, but don't make it look like a YouTube video, make it look like a proper blog article.
        Include a title, introduction, main points, and conclusion.

        Transcript:
        {transcription}

        Article:"""

        # Use direct HTTP request to Ollama API
        try:
            logger.info("Attempting to generate blog with Ollama...")
            response = requests.post(
                'http://localhost:11434/api/generate',
                json={
                    'model': 'llama3',
                    'prompt': prompt,
                    'max_tokens': 2000,
                    'temperature': 0.7,
                    'stream': False  # Disable streaming for simpler response handling
                }
            )
            
            if response.status_code != 200:
                logger.error(f"Ollama API error: {response.status_code} - {response.text}")
                return None
                
            try:
                result = response.json()
                if not result or 'response' not in result:
                    logger.error(f"Invalid response structure from Ollama: {result}")
                    return None
                    
                generated_content = result['response'].strip()
                if not generated_content:
                    logger.error("Empty content in Ollama response")
                    return None
                    
                logger.info("Successfully generated blog content")
                return generated_content
                
            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse Ollama response: {str(e)}")
                return None
                
        except requests.exceptions.RequestException as e:
            logger.error(f"Ollama API request failed: {str(e)}")
            return None
            
    except Exception as e:
        logger.error(f"Error in generate_blog_from_transcription: {str(e)}")
        return None

def blog_list(request):
    blog_articles = BlogPost.objects.filter(user=request.user)
    return render(request, "all-blogs.html", {'blog_articles': blog_articles})

def blog_details(request, pk):
    blog_article_detail = BlogPost.objects.get(id=pk)
    if request.user == blog_article_detail.user:
        return render(request, 'blog-details.html', {'blog_article_detail': blog_article_detail})
    else:
        return redirect('/')

def user_login(request):
    if request.method == 'POST':
        username = request.POST['username']
        password = request.POST['password']

        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect('/')
        else:
            error_message = "Invalid username or password"
            return render(request, 'login.html', {'error_message': error_message})
        
    return render(request, 'login.html')

def user_signup(request):
    if request.method == 'POST':
        username = request.POST['username']
        email = request.POST['email']
        password = request.POST['password']
        repeatPassword = request.POST['repeatPassword']

        if password == repeatPassword:
            try:
                user = User.objects.create_user(username, email, password)
                user.save()
                login(request, user)
                return redirect('/')
            except:
                error_message = 'Error creating account'
                return render(request, 'signup.html', {'error_message':error_message})
        else:
            error_message = 'Password do not match'
            return render(request, 'signup.html', {'error_message':error_message})
        
    return render(request, 'signup.html')

def user_logout(request):
    logout(request)
    return redirect('/')
