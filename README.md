# ContextLink AI – Real-Time Meeting Intelligence Assistant

A privacy-focused desktop application that provides real-time insights during professional meetings using Retrieval-Augmented Generation (RAG) and local LLM inference. ContextLink AI acts as your intelligent "knowledge companion," surfacing relevant information from your documentation in real-time.

## 🎯 What is ContextLink AI?

ContextLink AI combines three powerful capabilities:

1. **Real-Time Transcription** – Captures and transcribes meeting audio locally using `faster-whisper`
2. **Retrieval-Augmented Generation (RAG)** – Searches your local knowledge base (PDFs, docs, technical specs) for relevant context
3. **Intelligent Inference** – Uses the OpenRouter API to generate actionable insights, extract action items, and summarize meetings

### Use Cases

- **Technical Meetings**: Surface API specs, architectural decisions, and configuration details automatically
- **Project Reviews**: Reference project documentation and technical requirements without manual searching
- **Action Item Tracking**: Automatically identify and format action items with owners
- **Meeting Summaries**: Generate concise summaries with key decisions and next steps
- **Knowledge Management**: Build a searchable index of your team's institutional knowledge

## 🏗️ Project Architecture

```
ContextLink AI/
├── docs/                          # Your local knowledge base (PDFs, TXT, MD)
├── config/
│   ├── config.py                 # All configuration settings
│   └── __init__.py
├── src/
│   ├── rag_engine.py            # RAG search using ChromaDB
│   ├── transcription_engine.py  # Real-time audio transcription
│   ├── llm_integration.py       # OpenRouter API integration
│   ├── meeting_assistant.py     # Main orchestrator
│   ├── ui_main.py               # PyQt6 desktop UI
│   └── __init__.py
├── build_exe.py                  # Windows executable builder
├── RUN_APP.bat                   # Windows batch launcher
├── ContextLink_AI.nsi            # NSIS installer script
├── requirements.txt              # Python dependencies
├── .env.example                  # Environment template
├── INSTALLATION.md               # Detailed setup guide
└── README.md                     # This file
```

## 🚀 Quick Start

### Windows (Easiest)

1. **Download and Extract** the project
2. **Double-click** `RUN_APP.bat`
3. Wait for dependencies to install (first time only)
4. ContextLink AI will launch automatically

✨ That's it! No command line needed.

### Manual Setup (All Platforms)

#### 1. Clone and Setup

```bash
cd /home/user/AI-Projects
git clone <this-repo>
cd ContextLink-AI
```

#### 2. Install Dependencies

```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

#### 3. Configure API Keys

Create a `.env` file in the project root:

```bash
cat > .env << EOF
OPENROUTER_API_KEY=sk_live_your_key_here
DEBUG=False
EOF
```

Get your OpenRouter API key at: https://openrouter.ai/

#### 4. Add Your Knowledge Base

Create a `docs/` folder with your documentation:

```bash
mkdir -p docs
# Add your PDFs, text files, markdown files here
cp your_cv.txt docs/
cp project_docs.md docs/
cp technical_specs.pdf docs/
```

#### 5. Launch the Application

**With UI (Recommended):**
```bash
python src/ui_main.py
```

**Command-line Demo:**
```bash
python src/meeting_assistant.py
```

## 🎨 User Interface

The modern PyQt6 desktop application includes:

### Main Features
- **📝 Live Transcript** - Real-time meeting transcription display
- **💡 Insights** - AI-generated insights based on knowledge base
- **✅ Action Items** - Automatic action item extraction and tracking
- **📋 Summary** - Concise meeting summaries
- **📚 Knowledge Base** - Search and browse your documents

### Interface Elements
- **Sidebar Controls** - Start/stop meeting, adjust settings
- **Tabbed Content** - Switch between transcript, insights, actions, and summary
- **Real-time Updates** - Live word count, insights, and action item tracking
- **System Tray** - Minimize to tray when not in use
- **Settings Panel** - Configure API keys, models, and preferences

### Screenshot Preview

```
┌─────────────────────────────────────────────────────────┐
│ ContextLink AI - Meeting Intelligence Assistant         │
├──────────────────┬──────────────────────────────────────┤
│ ContextLink AI   │                                      │
│ Meeting Intel.   │  📝 TRANSCRIPT │ 💡 INSIGHTS        │
│                  │                                      │
│ ▶ Start Meeting  │  [Live meeting transcript display]  │
│ ⏹ End Meeting    │                                      │
│ ⏸ Pause         │  Word count: 342                     │
│                  │  Insights: 5                         │
│ Status: Ready    │  Action Items: 3                     │
│                  │                                      │
└──────────────────┴──────────────────────────────────────┘
```

## 🏗️ Building Windows Executable

Create a standalone `.exe` file that users can run without Python:

### Step 1: Build the Executable

```bash
python build_exe.py
```

This creates:
- `dist/ContextLink AI/` - Portable application
- `dist/Run_ContextLink_AI.bat` - Launcher script
- `ContextLink_AI.nsi` - Installer script

### Step 2: Test the Executable

```bash
dist\ContextLink AI\ContextLink AI.exe
```

Or use the launcher:
```bash
dist\Run_ContextLink_AI.bat
```

### Step 3: Create Windows Installer (Optional)

For a professional installer:

1. Download NSIS: https://nsis.sourceforge.io/Download
2. Run: `makensis ContextLink_AI.nsi`
3. Share the generated `dist/ContextLink_AI_Installer.exe`

### Distribution Options

| Option | Size | Installation | Portability |
|--------|------|--------------|-------------|
| Portable ZIP | 800 MB | None (extract) | USB drive friendly |
| Installer EXE | 300 MB | Full install | System integration |
| Batch Launcher | 800 MB | None | Easy to update |

**For detailed instructions, see [INSTALLATION.md](INSTALLATION.md)**

This runs a simulated meeting and shows:
- Real-time transcript simulation
- RAG-powered insight generation
- Automatic action item extraction
- Meeting summary generation

## 📚 Components

### RAG Engine (`src/rag_engine.py`)

Manages your local knowledge base:

```python
from rag_engine import RAGEngine

rag = RAGEngine("./docs")
rag.load_documents()

results = rag.search("API performance optimization", num_results=5)
for result in results:
    print(f"Content: {result['content']}")
    print(f"Source: {result['source']}")
```

**Features:**
- Automatic document chunking for optimal search
- Semantic similarity search using ChromaDB
- Support for .txt, .md files (PDF support coming soon)
- Metadata tracking for result attribution

### Transcription Engine (`src/transcription_engine.py`)

Real-time audio transcription:

```python
from transcription_engine import TranscriptionEngine

transcriber = TranscriptionEngine(model_size="base")

def on_transcript_update(text):
    print(f"New text: {text}")

transcriber.start_recording(callback=on_transcript_update)
# ... meeting happens ...
transcriber.stop_recording()

print(transcriber.get_transcript())
transcriber.save_transcript("meeting.txt")
```

**Features:**
- Uses `faster-whisper` for low-latency transcription
- Supports multiple languages (configured in `config.py`)
- Callback system for real-time updates
- Automatic transcript saving

### LLM Integration (`src/llm_integration.py`)

Connects to OpenRouter for intelligent processing:

```python
from llm_integration import LLMIntegration

llm = LLMIntegration(model="openai/gpt-3.5-turbo")

# Generate insights with RAG context
context_docs = ["API spec", "Architecture docs"]
insights = llm.generate_insights(transcript, context_docs)

# Extract action items
actions = llm.extract_action_items(transcript)

# Get summary
summary = llm.summarize_meeting(transcript)
```

**Features:**
- Pluggable LLM models via OpenRouter
- RAG-aware prompt engineering
- Action item extraction with owner assignment
- Meeting summarization

### Meeting Assistant (`src/meeting_assistant.py`)

Main orchestrator coordinating all components:

```python
from meeting_assistant import MeetingAssistant

assistant = MeetingAssistant(docs_path="./docs")
assistant.load_knowledge_base()

# Start listening to meeting
assistant.start_meeting()

# During meeting, insights are generated automatically
# ...

# End meeting and generate report
assistant.end_meeting()
```

## ⚙️ Configuration

All settings are in `config/config.py`:

```python
# LLM Settings
OPENROUTER_API_KEY = "your_key_here"

# RAG Settings
RAG_CHUNK_SIZE = 500  # Characters per chunk
RAG_SEARCH_RESULTS = 5  # Number of results

# Transcription Settings
WHISPER_MODEL = "base"  # tiny, small, base, medium, large
AUDIO_SAMPLE_RATE = 16000

# UI Settings
OVERLAY_WIDTH = 400
OVERLAY_HEIGHT = 600
OVERLAY_OPACITY = 0.95
```

## 📋 Available Models (OpenRouter)

You can use any model available on OpenRouter:

- `openai/gpt-3.5-turbo` – Fast and cost-effective (default)
- `openai/gpt-4` – Most capable
- `anthropic/claude-3-sonnet` – Excellent reasoning
- `meta-llama/llama-2-70b-chat` – Open source
- And many more...

Change the model in `LLMIntegration()`:

```python
llm = LLMIntegration(model="anthropic/claude-3-sonnet")
```

## 🔒 Privacy & Security

- **Local Transcription**: Audio is transcribed locally using `faster-whisper`, no audio sent to external services
- **Local RAG**: Your documents stay on your machine in ChromaDB
- **Optional LLM**: LLM inference via OpenRouter (only text sent, your audio never leaves your device)
- **No Cloud Sync**: All data remains local by default

## 🛠️ Development Roadmap

### Phase 1: Core RAG Engine ✅
- [x] ChromaDB document indexing
- [x] Semantic search
- [x] Metadata tracking

### Phase 2: Real-Time Transcription 🔄
- [x] Faster-whisper foundation
- [x] Multi-threaded audio capture
- [ ] Live system audio routing
- [ ] Streaming transcription callback

### Phase 3: LLM Integration ✅
- [x] OpenRouter API connection
- [x] Prompt engineering
- [x] Action item extraction
- [x] Meeting summarization

### Phase 4: UI Layer ✅
- [x] PyQt6 desktop application
- [x] Multi-tabbed interface
- [x] Real-time transcript display
- [x] Insights panel
- [x] Action items tracking
- [x] Settings dialog
- [x] System tray integration

### Phase 5: Windows Distribution ✅
- [x] PyInstaller executable build
- [x] NSIS installer script
- [x] Windows batch launcher
- [x] Installation guide
- [x] Portable version support

### Phase 6: Production Features (Coming Next)
- [ ] PDF document support
- [ ] Multi-language support
- [ ] Meeting recording and replay
- [ ] Calendar integration (Outlook/Google)
- [ ] Slack/Teams integration
- [ ] Real-time audio capture
- [ ] Performance optimization
- [ ] Dark mode UI theme

## 📖 Usage Examples

### Example 1: Load Documents and Search

```bash
python src/rag_engine.py
```

Output:
```
✓ Loaded sample documents
✓ Testing RAG Search
Query: What are the privacy requirements?
  Result 1: "All features must prioritize user privacy..."
```

### Example 2: Simulate a Meeting

```bash
python src/meeting_assistant.py
```

Output:
```
🚀 Initializing ContextLink AI Meeting Assistant...
📚 Loading knowledge base...
✓ Knowledge base ready with 2 documents

📝 Simulating meeting transcript...
[Transcribed]: Let's discuss the API performance...
[Transcribed]: The response times have increased...
[Transcribed]: Sarah, can you look at the database...

💡 Insights:
- Database optimization needed
- Implement caching for endpoints
- Set up Prometheus monitoring

✅ Action Items:
- [Sarah]: Optimize database queries
- [John]: Implement endpoint caching
- [Team]: Set up Prometheus monitoring
```

### Example 3: Manual API Usage

```python
from rag_engine import RAGEngine
from llm_integration import LLMIntegration

# Initialize
rag = RAGEngine("./docs")
rag.load_documents()

llm = LLMIntegration()

# During a meeting
transcript = "We need to optimize our API response times..."

# Search for relevant info
results = rag.search(transcript, num_results=3)
context = [r['content'] for r in results]

# Generate insights
insights = llm.generate_insights(transcript, context)
print(insights)

# Get action items
actions = llm.extract_action_items(transcript)
print(actions)
```

## 🐛 Troubleshooting

### "chromadb" module not found

```bash
pip install chromadb==0.4.21
```

### OpenRouter API Key errors

1. Get key from https://openrouter.ai/
2. Set in `.env` file: `OPENROUTER_API_KEY=sk_live_...`
3. Verify with: `echo $OPENROUTER_API_KEY`

### Audio capture not working

On Linux, you may need to install PyAudio dependencies:

```bash
sudo apt-get install portaudio19-dev
pip install pyaudio
```

### No documents found

1. Ensure `docs/` folder exists
2. Add `.txt` or `.md` files to `docs/`
3. Run: `python src/rag_engine.py` to verify

## 📚 Resources

- **ChromaDB Docs**: https://docs.trychroma.com/
- **Faster-Whisper**: https://github.com/guillaumekln/faster-whisper
- **OpenRouter API**: https://openrouter.ai/docs/
- **LangChain Docs**: https://python.langchain.com/

## 🎓 Learning Outcomes

By building ContextLink AI, you'll learn:

1. **RAG Architecture** – How to build search-augmented AI systems
2. **Real-Time Streaming** – Processing live audio and text streams
3. **LLM Integration** – Working with APIs and prompt engineering
4. **Desktop Apps** – Building professional Python applications
5. **System Design** – Coordinating multiple AI components

## 📄 License

MIT License - feel free to use in your portfolio, interviews, and production projects.

## 🚀 Next Steps

1. ✅ Setup complete - RAG engine ready
2. 🔄 Test with your own documents: `python src/rag_engine.py`
3. 🔄 Simulate a meeting: `python src/meeting_assistant.py`
4. ⏳ Phase 4 (UI Layer) - Coming soon
5. ⏳ Production deployment - Coming later

---

**Built with ❤️ for professionals who want smarter meetings**
