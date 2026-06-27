# ContextLink AI - Windows Quick Start Guide

Get ContextLink AI running on Windows in 5 minutes with the GUI, or create an installer in 10 minutes.

---

## ⚡ Fastest Way (5 minutes)

### 1. Download the Project

```bash
git clone https://github.com/moises3x/AI-Projects.git
cd AI-Projects
```

Or download as ZIP from GitHub and extract.

### 2. Double-Click `RUN_APP.bat`

That's it! The batch file will:
- ✅ Create a Python virtual environment
- ✅ Install all dependencies automatically
- ✅ Launch the ContextLink AI application

**First run may take 1-2 minutes** as dependencies install. Subsequent runs launch instantly.

### 3. Configure Your API Key

When the app launches:
1. Click **⚙ Open Settings**
2. Enter your OpenRouter API key (get free one at https://openrouter.ai)
3. Click **Save Settings**

### 4. Add Your Documents

1. Place documents in the `docs/` folder:
   - Text files (.txt)
   - Markdown (.md)
   - PDFs (optional - requires additional setup)

2. The RAG engine will index them automatically

### 5. Start Using

Click **▶ Start Meeting** to begin. The app will:
- Listen for audio input
- Transcribe meeting
- Generate insights from your documents
- Extract action items automatically
- Create meeting summary

---

## 📦 Build Windows Installer (10 minutes)

If you want a standalone `.exe` installer:

### Prerequisites

- Python 3.9+ (make sure you checked "Add Python to PATH" during install)
- ContextLink AI project downloaded

### Build Steps

1. **Open Command Prompt** in the project folder

2. **Run the build script:**
   ```bash
   python build_exe.py
   ```

   This creates:
   - `dist/ContextLink AI/` - Portable application (800 MB)
   - `dist/Run_ContextLink_AI.bat` - Launcher
   - `ContextLink_AI.nsi` - Installer script

3. **Test the built application:**
   ```bash
   dist\ContextLink AI\ContextLink AI.exe
   ```

4. **(Optional) Create Professional Installer:**

   Download NSIS: https://nsis.sourceforge.io/Download
   
   Then:
   ```bash
   makensis ContextLink_AI.nsi
   ```
   
   This creates `dist/ContextLink_AI_Installer.exe` (~300 MB) that users can double-click to install.

---

## 🎯 Distribution Options

### Option A: Share Portable Version (Simplest)

```bash
# After build_exe.py
# ZIP the dist/ContextLink AI folder
# Users extract and run ContextLink AI.exe
# Size: ~800 MB
```

**Pros:**
- No installation needed
- Works from USB drive
- Easy to update

**Cons:**
- Large file size
- No Start Menu integration

---

### Option B: Share Installer (Most Professional)

```bash
# After makensis ContextLink_AI.nsi
# Share dist/ContextLink_AI_Installer.exe
# Users run installer like normal Windows program
# Size: ~300 MB
```

**Pros:**
- Professional appearance
- Small file size
- Adds to Start Menu
- Uninstall support

**Cons:**
- Requires NSIS to build
- Requires admin privileges to install

---

### Option C: GitHub Releases (Best for Open Source)

1. Commit everything:
   ```bash
   git add -A
   git commit -m "v0.1.0 release"
   git tag -a v0.1.0 -m "Initial release"
   git push origin --tags
   ```

2. Create GitHub release at: https://github.com/moises3x/AI-Projects/releases

3. Attach both:
   - Portable: `dist/ContextLink AI.zip`
   - Installer: `dist/ContextLink_AI_Installer.exe`

4. Share release link with users

---

## 🚀 Running the Application

### From GUI

Just double-click:
- `RUN_APP.bat` - Easy launcher (Python required)
- `ContextLink AI.exe` - Direct executable (standalone)

### From Command Line

```bash
# Using batch launcher
RUN_APP.bat

# Using built executable
dist\ContextLink AI\ContextLink AI.exe

# Using Python directly (development)
python src/ui_main.py
```

---

## 🎨 Application Features

Once running, the GUI provides:

### Main Tabs

| Tab | Purpose |
|-----|---------|
| **📝 Transcript** | View live meeting transcription |
| **💡 Insights** | AI-generated insights from knowledge base |
| **✅ Action Items** | Automatic action item extraction |
| **📋 Summary** | Meeting synthesis & key points |
| **📚 Knowledge Base** | Search your documents |

### Sidebar Controls

- **▶ Start Meeting** - Begin listening to meeting
- **⏹ End Meeting** - Stop and generate outputs
- **⏸ Pause** - Pause transcription temporarily
- **💾 Export** - Save meeting record to file
- **⚙ Settings** - Configure API key and models

### Real-Time Stats

- Word count from transcript
- Number of insights generated
- Number of action items found
- Current status indicator

---

## 🔧 Troubleshooting

### Application Won't Start

**Issue:** "Python not found"
- **Fix:** Install Python 3.9+ from python.org
- **Ensure:** Check "Add Python to PATH" during installation

**Issue:** Dependencies error
- **Fix:** Delete `venv` folder and try again
- **Command:** `RUN_APP.bat` will recreate it

### Missing Audio Input

**Issue:** Application not capturing audio
- **Fix:** Check System Settings → Sound
- **Fix:** Allow app permission to use microphone
- **Fix:** Update audio drivers

### API Key Issues

**Issue:** "API key not configured"
- **Fix:** Open Settings (⚙ button)
- **Get key:** https://openrouter.ai (free tier available)
- **Enter:** Paste key in API Key field

### Knowledge Base Not Searching

**Issue:** "No results found"
- **Fix:** Add documents to `docs/` folder
- **Format:** Use .txt or .md files
- **Restart:** Restart application to reload docs

---

## 📊 System Requirements

### Minimum

- Windows 7 or later
- RAM: 4 GB
- Disk: 2 GB free
- CPU: Intel i5 or equivalent

### Recommended

- Windows 10/11
- RAM: 8+ GB
- Disk: 5 GB free (for models & docs)
- CPU: Intel i7 or AMD Ryzen 5+
- GPU: NVIDIA CUDA (optional, for faster processing)

---

## 🔑 Getting Your API Key

1. Visit: https://openrouter.ai
2. Sign up (free account)
3. Go to API Keys section
4. Copy your API key
5. Paste into ContextLink AI Settings

**No credit card required for free tier!**

---

## 📁 Project Structure

```
ContextLink AI/
├── RUN_APP.bat              ← Double-click to start
├── build_exe.py             ← Build Windows .exe
├── src/
│   ├── ui_main.py          ← Main GUI application
│   ├── rag_engine.py       ← Knowledge base search
│   ├── llm_integration.py  ← AI insights
│   ├── transcription_engine.py ← Audio input
│   └── meeting_assistant.py    ← Core orchestrator
├── docs/                    ← Add your documents here
├── config/
│   └── config.py           ← Settings configuration
└── requirements.txt        ← Python dependencies
```

---

## 📚 Adding Documents

### Supported Formats

- **Text files** (.txt) - Plain text
- **Markdown** (.md) - Formatted text
- **PDFs** (.pdf) - Requires additional setup

### Steps

1. Create documents or export from:
   - Word (.docx → .txt)
   - Google Docs → .txt
   - Confluence → .md
   - Notion → .md

2. Save to `docs/` folder

3. Restart application (or it auto-loads)

4. The RAG engine indexes them automatically

### Example Documents

```
docs/
├── project_guidelines.md      ← Team standards
├── technical_spec.md          ├── Architecture decisions
├── cv.txt                     ├── Your background
├── api_reference.txt          ├── API documentation
└── procedures.md              └── Team procedures
```

---

## 🎓 What's Happening Behind the Scenes

1. **Transcription** - Audio → Text (faster-whisper)
2. **RAG Search** - Text → Relevant docs (ChromaDB)
3. **LLM Processing** - Context → Insights (OpenRouter API)
4. **Display** - Results shown in GUI (PyQt6)

**All local data stays on your machine!** Only transcribed text is sent to LLM API.

---

## 🚀 Next Steps

1. ✅ Run `RUN_APP.bat`
2. ✅ Configure API key in Settings
3. ✅ Add documents to `docs/` folder
4. ✅ Click "▶ Start Meeting"
5. ✅ Experience real-time AI insights!

---

## 💡 Tips

- **Keep docs organized** - Use meaningful filenames
- **Test with sample docs** first before adding all documents
- **Use shorter models** (tiny/small) for faster transcription
- **Smaller docs** (< 100 pages each) for better search results
- **Check audio levels** before starting meetings

---

## 🆘 Need Help?

- **GitHub Issues:** https://github.com/moises3x/AI-Projects/issues
- **Documentation:** See `INSTALLATION.md` for detailed guides
- **OpenRouter Help:** https://openrouter.ai/docs/
- **Windows Issues:** Check Windows Event Viewer for error details

---

## 📝 License

MIT License - Free to use, modify, and distribute

---

**Version:** 0.1.0  
**Last Updated:** 2024  
**Ready for Production:** ✅
