# AI Blog Generator

**[Open the interactive web demo](https://vid2article-sidg.vercel.app)** · [Demo scope, limitations and local setup](WEB_DEMO.md)

An intelligent web application that converts YouTube videos into well-written blog articles using AI technology. Built with Django and powered by AssemblyAI for transcription and Ollama for content generation.

## Features

- 🎥 YouTube video processing
- 🎙️ Audio extraction and transcription
- ✍️ AI-powered blog article generation
- 👤 User authentication system
- 📝 Blog post management
- 💾 Save and view generated articles
- 🎨 Modern UI with Tailwind CSS

## Prerequisites

Before running this project, make sure you have the following installed:

- Python 3.8 or higher
- FFmpeg
- Ollama (running locally)
- AssemblyAI API key

## Installation

1. Clone the repository:
```bash
git clone https://github.com/yourusername/ai-blog-article-generator.git
cd ai-blog-article-generator
```

2. Create and activate a virtual environment:
```bash
python -m venv venv
# On Windows
venv\Scripts\activate
# On macOS/Linux
source venv/bin/activate
```

3. Install required packages:
```bash
pip install -r requirements.txt
```

4. Set up environment variables:
Create a `.env` file in the project root and add:
```
ASSEMBLYAI_API_KEY=your_api_key_here
```

5. Run migrations:
```bash
python manage.py migrate
```

6. Start the development server:
```bash
python manage.py runserver
```

## Usage

1. Start Ollama locally:
```bash
ollama serve
```

2. Access the application at `http://localhost:8000`

3. Sign up or log in to your account

4. Enter a YouTube video URL in the input field

5. Click "Generate" to create a blog article

6. View and manage your generated articles in the "Saved Blog Posts" section

## Technical Stack

- **Backend**: Django
- **Frontend**: HTML, Tailwind CSS
- **AI/ML**: 
  - AssemblyAI for audio transcription
  - Ollama for content generation
- **Media Processing**: FFmpeg, yt-dlp
- **Database**: SQLite (default)

## Project Structure

```
ai-blog-article-generator/
├── ai_blog_app/          # Main Django project
├── blog_generator/       # Main application
│   ├── views.py         # View logic
│   ├── models.py        # Database models
│   └── urls.py          # URL routing
├── templates/           # HTML templates
├── media/              # Generated audio files
├── static/             # Static files
└── manage.py           # Django management script
```

## Contributing

1. Fork the repository
2. Create your feature branch (`git checkout -b feature/AmazingFeature`)
3. Commit your changes (`git commit -m 'Add some AmazingFeature'`)
4. Push to the branch (`git push origin feature/AmazingFeature`)
5. Open a Pull Request

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Acknowledgments

- [AssemblyAI](https://www.assemblyai.com/) for transcription services
- [Ollama](https://ollama.ai/) for local LLM capabilities
- [Django](https://www.djangoproject.com/) for the web framework
- [Tailwind CSS](https://tailwindcss.com/) for styling

## Author

Created by [@sidg2hp](https://github.com/sidg2hp) 