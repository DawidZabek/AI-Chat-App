# Gemini AI Studio

Project for "BI and AI in Business" classes.
A browser-based chat interface for the [Google Gemini API](https://ai.google.dev/), built with Flask and vanilla JavaScript.

## Features

- **Model selection** — live dropdown populated from the API; supports any model string
- **System prompt** — configurable per session
- **File attachments** — drag-and-drop or click to attach images, PDFs, audio, video, and text files
- **Google Web Search grounding** — toggle to let the model cite live web sources
- **Streaming responses** — text appears token by token via Server-Sent Events
- **Process logs** — timestamped request lifecycle visible in the sidebar
- **Statistics** — prompt / output / total token counts and response time
- **Sources** — linked web sources returned by search grounding

## Requirements

- Python 3.12+
- A [Gemini API key](https://aistudio.google.com/app/apikey)
- [uv](https://docs.astral.sh/uv/) (recommended) or pip

## Setup

```bash
# 1. Clone the repo
git clone https://github.com/YOUR_USERNAME/YOUR_REPO_NAME.git
cd YOUR_REPO_NAME

# 2. Create and activate a virtual environment
uv venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

# 3. Install dependencies
uv sync

# 4. Add your API key
echo "GEMINI_API_KEY=your_key_here" > .env

# 5. Run
flask run
```

Then open [http://localhost:5000](http://localhost:5000).

## Project structure

```
.
├── app.py                  # Flask application
├── templates/
│   └── index.html          # Single-page frontend
├── pyproject.toml          # Dependencies
├── uv.lock                 # Pinned dependency versions
├── .python-version         # Python version pin
└── .env                    # API key (not committed)
```

## Environment variables

| Variable | Description |
|---|---|
| `GEMINI_API_KEY` | Your Google Gemini API key |
