"""
Build script for creating ContextLink AI Windows executable
Uses PyInstaller to package the application
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).parent
DIST_DIR = PROJECT_ROOT / "dist"
BUILD_DIR = PROJECT_ROOT / "build"


def clean_previous_builds():
    """Remove previous build artifacts"""
    print("🧹 Cleaning previous builds...")
    for directory in [DIST_DIR, BUILD_DIR]:
        if directory.exists():
            shutil.rmtree(directory)
            print(f"  Removed {directory}")


def create_spec_file():
    """Create PyInstaller spec file"""
    spec_content = f"""# -*- mode: python ; coding: utf-8 -*-

block_cipher = None

a = Analysis(
    [r'{PROJECT_ROOT / "src" / "ui_main.py"}'],
    pathex=[r'{PROJECT_ROOT}'],
    binaries=[],
    datas=[
        (r'{PROJECT_ROOT / "config"}', 'config'),
        (r'{PROJECT_ROOT / "docs"}', 'docs'),
    ],
    hiddenimports=[
        'PyQt6.QtCore',
        'PyQt6.QtGui',
        'PyQt6.QtWidgets',
        'PyQt6.QtCharts',
        'chromadb',
        'faster_whisper',
        'numpy',
    ],
    hookspath=[],
    hooksconfig={{}},
    runtime_hooks=[],
    excludedimports=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name='ContextLink AI',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='ContextLink AI',
)
"""
    spec_file = PROJECT_ROOT / "ContextLink_AI.spec"
    with open(spec_file, 'w') as f:
        f.write(spec_content)
    print(f"✓ Created spec file: {spec_file}")
    return spec_file


def build_executable():
    """Build the executable using PyInstaller"""
    print("\n🔨 Building executable...")

    spec_file = create_spec_file()

    # Run PyInstaller
    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--onefile",
        "--windowed",
        "--icon=None",
        "--distpath",
        str(DIST_DIR),
        "--buildpath",
        str(BUILD_DIR),
        str(spec_file),
    ]

    try:
        result = subprocess.run(cmd, check=True, capture_output=False)
        print("✓ Executable built successfully")
        return True
    except subprocess.CalledProcessError as e:
        print(f"✗ Build failed: {e}")
        return False


def create_installer():
    """Create NSIS installer"""
    print("\n📦 Creating installer...")

    nsis_script = f"""
; ContextLink AI Installer Script
; Generated automatically

!include "MUI2.nsh"

Name "ContextLink AI v0.1.0"
OutFile "{DIST_DIR}\\ContextLink_AI_Installer.exe"
InstallDir "$PROGRAMFILES\\ContextLink AI"

; MUI Settings
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_DIRECTORY
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH

!insertmacro MUI_LANGUAGE "English"

Section "Install"
    SetOutPath "$INSTDIR"
    File "{DIST_DIR}\\ContextLink AI\\*.*"

    ; Create shortcuts
    SetOutPath "$SMPROGRAMS\\ContextLink AI"
    CreateShortcut "$SMPROGRAMS\\ContextLink AI\\ContextLink AI.lnk" "$INSTDIR\\ContextLink AI.exe"
    CreateShortcut "$SMPROGRAMS\\ContextLink AI\\Uninstall.lnk" "$INSTDIR\\Uninstall.exe"

    ; Add to Start Menu
    SetOutPath "$SMPROGRAMS"
    CreateDirectory "$SMPROGRAMS\\ContextLink AI"
SectionEnd

Section "Uninstall"
    RMDir /r "$INSTDIR"
    RMDir /r "$SMPROGRAMS\\ContextLink AI"
SectionEnd
"""

    nsis_file = PROJECT_ROOT / "ContextLink_AI.nsi"
    with open(nsis_file, 'w') as f:
        f.write(nsis_script)

    print(f"✓ Created NSIS script: {nsis_file}")
    print("\nℹ️  To create the installer, install NSIS from https://nsis.sourceforge.io")
    print(f"   Then run: makensis {nsis_file}")

    return nsis_file


def copy_docs():
    """Copy documentation and example files"""
    print("\n📄 Copying documentation...")

    docs_dest = DIST_DIR / "ContextLink AI" / "docs"
    if docs_dest.exists():
        shutil.rmtree(docs_dest)

    shutil.copytree(PROJECT_ROOT / "docs", docs_dest, ignore=shutil.ignore_patterns("*.pdf"))
    print(f"✓ Copied docs to {docs_dest}")


def create_batch_launcher():
    """Create a batch file launcher for the executable"""
    print("\n🚀 Creating launcher scripts...")

    batch_content = f"""@echo off
REM ContextLink AI Launcher
cd /d "%~dp0"
start "" "ContextLink AI\\ContextLink AI.exe"
"""

    batch_file = DIST_DIR / "Run_ContextLink_AI.bat"
    with open(batch_file, 'w') as f:
        f.write(batch_content)

    print(f"✓ Created launcher: {batch_file}")


def print_summary():
    """Print build summary"""
    print("\n" + "="*60)
    print("✅ BUILD COMPLETE")
    print("="*60)

    exe_path = DIST_DIR / "ContextLink AI" / "ContextLink AI.exe"
    if exe_path.exists():
        size_mb = exe_path.stat().st_size / (1024 * 1024)
        print(f"\n📦 Executable created: {exe_path}")
        print(f"   Size: {size_mb:.1f} MB")

    print("\n📋 Distribution contents:")
    if DIST_DIR.exists():
        for item in DIST_DIR.glob("*"):
            if item.is_dir():
                print(f"   📁 {item.name}/")
            else:
                print(f"   📄 {item.name}")

    print("\n🚀 Next steps:")
    print("   1. Option A (Portable): Share the 'ContextLink AI' folder")
    print("   2. Option B (Installer): Create installer with NSIS (see instructions above)")
    print("   3. Test by running: Run_ContextLink_AI.bat")

    print("\n📝 Requirements for end-users:")
    print("   - Windows 7 or later")
    print("   - Python 3.9+ (included in packaged version)")
    print("   - OpenRouter API key (for LLM features)")


def main():
    """Main build process"""
    print("🔧 ContextLink AI - Windows Executable Builder")
    print("="*60)

    # Check dependencies
    print("\n✓ Checking dependencies...")
    try:
        import PyInstaller
        print("  ✓ PyInstaller found")
    except ImportError:
        print("  ✗ PyInstaller not found")
        print("  Install with: pip install pyinstaller")
        sys.exit(1)

    # Build process
    clean_previous_builds()
    success = build_executable()

    if success:
        copy_docs()
        create_batch_launcher()
        nsis_file = create_installer()
        print_summary()

        print("\n" + "="*60)
        print("To distribute this application:")
        print("="*60)
        print("\n Option 1: Portable Version (No Installation)")
        print("  - Zip the 'dist/ContextLink AI' folder")
        print("  - Users extract and run 'ContextLink AI.exe'")
        print("\n Option 2: Installer (Professional)")
        print("  - Install NSIS: https://nsis.sourceforge.io/")
        print(f"  - Run: makensis {nsis_file}")
        print("  - Distribute the generated .exe installer")
        print("\n Option 3: Include Batch Launcher")
        print(f"  - Use: {DIST_DIR / 'Run_ContextLink_AI.bat'}")

    else:
        print("\n✗ Build failed. Check the errors above.")
        sys.exit(1)


if __name__ == "__main__":
    main()
