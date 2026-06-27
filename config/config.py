"""
Configuration settings for ContextLink AI
"""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Project paths
PROJECT_ROOT = Path(__file__).parent.parent
DOCS_PATH = PROJECT_ROOT / "docs"
CACHE_PATH = PROJECT_ROOT / ".cache"
CHROMA_DB_PATH = CACHE_PATH / ".chroma_db"

# Create necessary directories
CACHE_PATH.mkdir(exist_ok=True)
DOCS_PATH.mkdir(exist_ok=True)

# LLM Configuration
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"

# RAG Configuration
RAG_COLLECTION_NAME = "contextlink_docs"
RAG_CHUNK_SIZE = 500
RAG_SEARCH_RESULTS = 5

# Transcription Configuration
WHISPER_MODEL = "base"  # Can be: tiny, small, base, medium, large
WHISPER_LANGUAGE = "en"
AUDIO_SAMPLE_RATE = 16000
AUDIO_CHUNK_SIZE = 1024

# UI Configuration
OVERLAY_WIDTH = 400
OVERLAY_HEIGHT = 600
OVERLAY_OPACITY = 0.95
OVERLAY_ALWAYS_ON_TOP = True

# Application Settings
DEBUG = os.getenv("DEBUG", "False").lower() == "true"
LOG_LEVEL = "INFO" if not DEBUG else "DEBUG"

# System Prompt for LLM
SYSTEM_PROMPT = """You are an intelligent meeting companion for ContextLink AI.
You listen to the transcript and provide relevant insights based ONLY on the loaded documentation.

When responding:
- Keep responses concise (1-2 sentences for definitions, 3-5 bullets for action items)
- If a technical term is mentioned, provide a 1-sentence definition from the knowledge base
- If an action item is agreed upon, list it as a bullet point
- Be professional and non-intrusive
- If you cannot find relevant information, say "Not found in knowledge base"
- Always cite the source of your information"""
