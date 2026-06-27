# ContextLink AI - Installation & Setup Guide

Complete guide for installing and running ContextLink AI on Windows, macOS, and Linux.

## Table of Contents

1. [Quick Start (Windows)](#quick-start-windows)
2. [Development Installation](#development-installation)
3. [Building Windows Executable](#building-windows-executable)
4. [Creating an Installer](#creating-an-installer)
5. [Deployment & Distribution](#deployment--distribution)
6. [Troubleshooting](#troubleshooting)

---

## Quick Start (Windows)

### Prerequisites

- Windows 7 or later
- Python 3.9 or later
- OpenRouter API key (free account at https://openrouter.ai)

### Installation Steps

1. **Download the Project**
   ```bash
   git clone https://github.com/moises3x/AI-Projects.git
   cd AI-Projects
   ```

2. **Run the Setup Script**
   Simply double-click: `RUN_APP.bat`

   This will:
   - Create a Python virtual environment
   - Install all dependencies
   - Launch ContextLink AI

3. **Configure API Key**
   - First time running, the app will ask for your OpenRouter API key
   - Get one for free at: https://openrouter.ai/
   - Enter it in the Settings dialog

4. **Add Your Documents**
   - Place PDFs, Word docs, or text files in the `docs/` folder
   - The RAG engine will index them automatically

5. **Start Using**
   - Click "▶ Start Meeting" to begin
   - AI will listen and provide insights automatically
   - View transcripts, action items, and summaries

---

## Development Installation

For developers who want to modify the source code:

### Prerequisites

- Python 3.9+
- pip (Python package manager)
- Git
- A text editor or IDE (VS Code recommended)

### Step-by-Step Setup

1. **Clone Repository**
   ```bash
   git clone https://github.com/moises3x/AI-Projects.git
   cd AI-Projects
   ```

2. **Create Virtual Environment**
   ```bash
   # Windows
   python -m venv venv
   venv\Scripts\activate

   # macOS/Linux
   python3 -m venv venv
   source venv/bin/activate
   ```

3. **Install Dependencies**
   ```bash
   pip install -r requirements.txt
   ```

4. **Set Up Environment Variables**
   ```bash
   # Copy template
   copy .env.example .env

   # Edit .env and add your API key
   # On macOS/Linux use: cp .env.example .env && nano .env
   ```

   Edit `.env`:
   ```
   OPENROUTER_API_KEY=sk_live_your_key_here
   DEBUG=False
   ```

5. **Add Sample Documents**
   ```bash
   mkdir -p docs
   # Add your documents to the docs/ folder
   ```

6. **Run the Application**
   ```bash
   python src/ui_main.py
   ```

---

## Building Windows Executable

Create a standalone .exe file that doesn't require Python to be installed.

### Prerequisites

- Windows 7 or later
- Python 3.9+ installed
- All requirements installed (see Development Installation)

### Build Steps

1. **Install Build Tools**
   ```bash
   pip install PyInstaller==6.1.0
   ```

2. **Run Build Script**
   ```bash
   python build_exe.py
   ```

   The script will:
   - Clean previous builds
   - Create a spec file for PyInstaller
   - Build the executable
   - Create the installer script
   - Copy documentation and resources

3. **Find Your Executable**
   
   The built files are in `dist/` folder:
   ```
   dist/
   ├── ContextLink AI/
   │   ├── ContextLink AI.exe      ← Main executable
   │   ├── _internal/              ← All dependencies
   │   └── docs/                   ← Documentation
   └── Run_ContextLink_AI.bat       ← Launcher script
   ```

4. **Test the Executable**
   ```bash
   dist\ContextLink AI\ContextLink AI.exe
   ```

   Or use the launcher:
   ```bash
   dist\Run_ContextLink_AI.bat
   ```

### Output Summary

After successful build, you get:

- **Portable Version**: `dist/ContextLink AI/` folder (no installation needed)
- **Launcher Script**: `dist/Run_ContextLink_AI.bat`
- **Installer Script**: `ContextLink_AI.nsi` (for NSIS)

---

## Creating an Installer

Create a professional Windows installer (.exe) for easy distribution.

### Using NSIS (Recommended)

**NSIS** (Nullsoft Scriptable Install System) is the best way to create a professional installer.

#### Step 1: Install NSIS

1. Download from: https://nsis.sourceforge.io/Download
2. Run the installer (default options are fine)
3. Add NSIS to your PATH:
   - Windows: Usually `C:\Program Files (x86)\NSIS`

#### Step 2: Build Installer

1. First, build the executable:
   ```bash
   python build_exe.py
   ```

2. Edit the generated `ContextLink_AI.nsi` file if needed

3. Create the installer:
   ```bash
   # Right-click ContextLink_AI.nsi → Compile NSIS Script
   # Or from command line:
   "C:\Program Files (x86)\NSIS\makensis.exe" ContextLink_AI.nsi
   ```

4. Your installer is ready:
   ```
   dist/ContextLink_AI_Installer.exe
   ```

### Using Inno Setup (Alternative)

Inno Setup is simpler for basic installers. Create `ContextLink_AI.iss`:

```ini
[Setup]
AppName=ContextLink AI
AppVersion=0.1.0
DefaultDirName={pf}\ContextLink AI
DefaultGroupName=ContextLink AI
OutputDir=dist
OutputBaseFilename=ContextLink_AI_Setup

[Files]
Source: "dist\ContextLink AI\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs

[Shortcuts]
Name: "{group}\ContextLink AI"; Filename: "{app}\ContextLink AI.exe"
Name: "{group}\Uninstall"; Filename: "{uninstallexe}"

[Run]
Filename: "{app}\ContextLink AI.exe"; Description: "Launch ContextLink AI"; Flags: postinstall nowait skipifsilent
```

---

## Deployment & Distribution

### Option 1: Portable Version (Simplest)

For users who want no installation:

1. Build executable: `python build_exe.py`
2. Zip the `dist/ContextLink AI/` folder
3. Share the zip file
4. Users extract and run `ContextLink AI.exe`

**Advantages:**
- No installation needed
- Works from USB drive
- Easy to update (just replace files)
- No registry modifications

**File size:** ~800 MB (includes all Python dependencies)

### Option 2: Installer (Professional)

For a professional installer experience:

1. Build executable: `python build_exe.py`
2. Create installer with NSIS (see section above)
3. Share `ContextLink_AI_Installer.exe`
4. Users run installer like any other Windows program

**Advantages:**
- Professional appearance
- Adds to Start Menu
- Uninstall support
- System integration

**File size:** ~300 MB (compressed installer)

### Option 3: GitHub Releases

Distribute via GitHub:

1. Create a GitHub release
2. Attach both:
   - Portable zip file
   - Installer .exe
3. Users download from release page

```bash
# Tag the release
git tag -a v0.1.0 -m "Initial ContextLink AI release"
git push origin v0.1.0

# Then create release on GitHub with attachments
```

### Distribution Checklist

- [x] Build executable successfully
- [ ] Test on clean Windows machine
- [ ] Include README in distribution
- [ ] Include license (MIT)
- [ ] Provide API key setup instructions
- [ ] Provide example documents
- [ ] Create release notes

---

## Troubleshooting

### Installation Issues

#### "Python not found"
- Download Python from https://www.python.org
- During installation, **check "Add Python to PATH"**
- Restart after installation
- Verify: Open cmd, run `python --version`

#### "pip: command not found"
- Reinstall Python with "Add Python to PATH" option
- Or manually add Python to PATH:
  - Windows: Settings → Environment Variables → Add Python folder

#### "Module not found" errors
```bash
# Reinstall all dependencies
pip install --upgrade -r requirements.txt

# Or clean install
pip uninstall -y -r requirements.txt
pip install -r requirements.txt
```

### Runtime Issues

#### "OpenRouter API key not configured"
1. Get free API key: https://openrouter.ai
2. Open Settings in the app
3. Enter API key in "API Key" field
4. Click "Save Settings"

#### Audio not working
- Windows: Install audio drivers for your device
- PyAudio issues: 
  ```bash
  pip install --upgrade pyaudio
  ```
- Check System Settings → Sound settings

#### Slow transcription
- Use smaller model: Settings → Transcription Model → "small" or "tiny"
- Get higher CPU/GPU for faster processing
- Ensure no other heavy applications running

#### Application crashes

If the app crashes:

1. **Check error message** - Note the full error
2. **Run in debug mode** - Edit `.env`:
   ```
   DEBUG=True
   ```
3. **Check logs** - Look for error messages in console
4. **Report issue** - Create issue on GitHub with:
   - Error message
   - Windows version
   - Steps to reproduce
   - Logs from debug mode

---

## System Requirements

### Minimum (Portable Usage)

- **OS**: Windows 7 or later
- **RAM**: 4 GB
- **Disk**: 2 GB free space
- **Processor**: Intel i5 or equivalent

### Recommended (Optimal Performance)

- **OS**: Windows 10/11
- **RAM**: 8+ GB
- **Disk**: 5 GB free space (for models and docs)
- **Processor**: Intel i7 or AMD Ryzen 5+
- **GPU**: NVIDIA CUDA (for faster transcription)

---

## Advanced Configuration

### Custom Model Selection

Edit `config/config.py`:

```python
# Whisper transcription model
WHISPER_MODEL = "base"  # Options: tiny, small, base, medium, large

# LLM model
# Can use any model from OpenRouter:
# - openai/gpt-3.5-turbo (fast, cheap)
# - openai/gpt-4 (most capable)
# - anthropic/claude-3-sonnet (best reasoning)
```

### Custom Document Location

Edit `.env`:

```bash
DOCS_PATH=/path/to/your/documents
```

Or edit `config/config.py`:

```python
DOCS_PATH = Path("/custom/docs/location")
```

### Performance Tuning

Edit `config/config.py`:

```python
# Reduce chunk size for faster search (less accurate)
RAG_CHUNK_SIZE = 300

# Return fewer results (faster but less context)
RAG_SEARCH_RESULTS = 3

# Smaller transcription model (faster but less accurate)
WHISPER_MODEL = "small"
```

---

## Support & Resources

- **GitHub Issues**: https://github.com/moises3x/AI-Projects/issues
- **OpenRouter Docs**: https://openrouter.ai/docs/
- **PyQt6 Documentation**: https://www.riverbankcomputing.com/software/pyqt/
- **ChromaDB Guide**: https://docs.trychroma.com/

---

## License

MIT License - See LICENSE file for details

---

**Last Updated:** 2024  
**Version:** 0.1.0
