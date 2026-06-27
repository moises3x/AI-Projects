"""
ContextLink AI - Main UI Application
PyQt6-based desktop application with meeting intelligence overlay
"""

import sys
from pathlib import Path
import threading
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QLabel, QTextEdit, QListWidget, QListWidgetItem,
    QTabWidget, QLineEdit, QComboBox, QSpinBox, QCheckBox,
    QSplitter, QStatusBar, QSystemTrayIcon, QMenu, QDialog,
    QMessageBox
)
from PyQt6.QtCore import Qt, QTimer, pyqtSignal, QObject, QThread
from PyQt6.QtGui import QIcon, QFont, QColor, QTextCursor
from PyQt6.QtCharts import QChart, QChartView, QLineSeries
from PyQt6.QtCore import QPointF

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from meeting_assistant import MeetingAssistant
from config.config import (
    OVERLAY_WIDTH, OVERLAY_HEIGHT, OVERLAY_ALWAYS_ON_TOP,
    DOCS_PATH, WHISPER_MODEL, DEBUG
)


class TranscriptWorker(QObject):
    """Worker thread for transcription updates"""
    transcript_updated = pyqtSignal(str)
    insight_generated = pyqtSignal(str)
    action_item_found = pyqtSignal(str)

    def __init__(self, assistant: MeetingAssistant):
        super().__init__()
        self.assistant = assistant
        self.running = False

    def run(self):
        """Simulate transcription and generate insights"""
        self.running = True
        # This will be connected to real transcription in the future
        pass

    def stop(self):
        self.running = False


class ContextLinkUI(QMainWindow):
    """Main application window for ContextLink AI"""

    def __init__(self):
        super().__init__()
        self.assistant = MeetingAssistant()
        self.meeting_active = False
        self.init_ui()
        self.setup_tray()

    def init_ui(self):
        """Initialize the user interface"""
        self.setWindowTitle("ContextLink AI - Meeting Intelligence Assistant")
        self.setGeometry(100, 100, 1200, 800)

        # Main widget and layout
        main_widget = QWidget()
        self.setCentralWidget(main_widget)
        main_layout = QHBoxLayout(main_widget)

        # Left sidebar - Controls
        self.setup_sidebar(main_layout)

        # Right panel - Main content with tabs
        self.setup_content_area(main_layout)

        # Status bar
        self.status_bar = QStatusBar()
        self.setStatusBar(self.status_bar)
        self.status_bar.showMessage("Ready")

        # Style
        self.apply_stylesheet()

        # Timer for periodic updates
        self.update_timer = QTimer()
        self.update_timer.timeout.connect(self.update_status)
        self.update_timer.start(1000)

    def setup_sidebar(self, parent_layout):
        """Create left sidebar with controls"""
        sidebar = QWidget()
        sidebar.setMaximumWidth(300)
        sidebar.setMinimumWidth(250)
        sidebar_layout = QVBoxLayout(sidebar)

        # Logo/Title
        title = QLabel("ContextLink AI")
        title_font = QFont()
        title_font.setPointSize(16)
        title_font.setBold(True)
        title.setFont(title_font)
        sidebar_layout.addWidget(title)

        subtitle = QLabel("Meeting Intelligence")
        subtitle_font = QFont()
        subtitle_font.setPointSize(10)
        subtitle.setFont(subtitle_font)
        subtitle.setStyleSheet("color: #666;")
        sidebar_layout.addWidget(subtitle)

        sidebar_layout.addSpacing(20)

        # Meeting Control Buttons
        self.start_button = QPushButton("▶ Start Meeting")
        self.start_button.setMinimumHeight(40)
        self.start_button.clicked.connect(self.start_meeting)
        sidebar_layout.addWidget(self.start_button)

        self.stop_button = QPushButton("⏹ End Meeting")
        self.stop_button.setMinimumHeight(40)
        self.stop_button.setEnabled(False)
        self.stop_button.clicked.connect(self.end_meeting)
        sidebar_layout.addWidget(self.stop_button)

        self.pause_button = QPushButton("⏸ Pause")
        self.pause_button.setMinimumHeight(35)
        self.pause_button.setEnabled(False)
        sidebar_layout.addWidget(self.pause_button)

        sidebar_layout.addSpacing(15)

        # Status indicator
        self.status_label = QLabel("Status: Ready")
        self.status_label.setStyleSheet("color: #28a745; font-weight: bold;")
        sidebar_layout.addWidget(self.status_label)

        # Meeting stats
        self.transcript_count_label = QLabel("Transcript: 0 words")
        sidebar_layout.addWidget(self.transcript_count_label)

        self.insights_count_label = QLabel("Insights: 0")
        sidebar_layout.addWidget(self.insights_count_label)

        self.actions_count_label = QLabel("Action Items: 0")
        sidebar_layout.addWidget(self.actions_count_label)

        sidebar_layout.addSpacing(20)

        # Quick Settings
        settings_label = QLabel("Settings")
        settings_font = QFont()
        settings_font.setBold(True)
        settings_label.setFont(settings_font)
        sidebar_layout.addWidget(settings_label)

        sidebar_layout.addWidget(QLabel("Whisper Model:"))
        self.model_combo = QComboBox()
        self.model_combo.addItems(["tiny", "small", "base", "medium", "large"])
        self.model_combo.setCurrentText(WHISPER_MODEL)
        sidebar_layout.addWidget(self.model_combo)

        sidebar_layout.addWidget(QLabel("Search Results:"))
        self.search_results_spin = QSpinBox()
        self.search_results_spin.setValue(5)
        self.search_results_spin.setMinimum(1)
        self.search_results_spin.setMaximum(20)
        sidebar_layout.addWidget(self.search_results_spin)

        # Export button
        sidebar_layout.addSpacing(15)
        export_button = QPushButton("💾 Export Meeting Record")
        export_button.clicked.connect(self.export_meeting)
        sidebar_layout.addWidget(export_button)

        # Settings button
        settings_button = QPushButton("⚙ Open Settings")
        settings_button.clicked.connect(self.open_settings)
        sidebar_layout.addWidget(settings_button)

        sidebar_layout.addStretch()

        # About section
        about_label = QLabel("v0.1.0 | Privacy-First Meeting Intelligence")
        about_label.setStyleSheet("color: #999; font-size: 10px;")
        about_label.setWordWrap(True)
        sidebar_layout.addWidget(about_label)

        parent_layout.addWidget(sidebar)

    def setup_content_area(self, parent_layout):
        """Create main content area with tabs"""
        self.tabs = QTabWidget()

        # Tab 1: Live Transcript
        self.transcript_tab = QWidget()
        self.setup_transcript_tab()
        self.tabs.addTab(self.transcript_tab, "📝 Transcript")

        # Tab 2: Insights
        self.insights_tab = QWidget()
        self.setup_insights_tab()
        self.tabs.addTab(self.insights_tab, "💡 Insights")

        # Tab 3: Action Items
        self.actions_tab = QWidget()
        self.setup_actions_tab()
        self.tabs.addTab(self.actions_tab, "✅ Action Items")

        # Tab 4: Summary
        self.summary_tab = QWidget()
        self.setup_summary_tab()
        self.tabs.addTab(self.summary_tab, "📋 Summary")

        # Tab 5: Knowledge Base
        self.kb_tab = QWidget()
        self.setup_kb_tab()
        self.tabs.addTab(self.kb_tab, "📚 Knowledge Base")

        parent_layout.addWidget(self.tabs)

    def setup_transcript_tab(self):
        """Setup live transcript display tab"""
        layout = QVBoxLayout(self.transcript_tab)

        header = QLabel("Live Meeting Transcript")
        header_font = QFont()
        header_font.setBold(True)
        header.setFont(header_font)
        layout.addWidget(header)

        self.transcript_display = QTextEdit()
        self.transcript_display.setReadOnly(True)
        self.transcript_display.setFont(QFont("Courier", 10))
        self.transcript_display.setStyleSheet("""
            QTextEdit {
                background-color: #f5f5f5;
                border: 1px solid #ddd;
                border-radius: 4px;
                padding: 8px;
            }
        """)
        layout.addWidget(self.transcript_display)

        # Controls
        control_layout = QHBoxLayout()
        clear_btn = QPushButton("Clear Transcript")
        clear_btn.clicked.connect(self.clear_transcript)
        control_layout.addWidget(clear_btn)

        copy_btn = QPushButton("Copy to Clipboard")
        copy_btn.clicked.connect(self.copy_transcript)
        control_layout.addWidget(copy_btn)

        control_layout.addStretch()
        layout.addLayout(control_layout)

    def setup_insights_tab(self):
        """Setup insights display tab"""
        layout = QVBoxLayout(self.insights_tab)

        header = QLabel("AI-Generated Insights")
        header_font = QFont()
        header_font.setBold(True)
        header.setFont(header_font)
        layout.addWidget(header)

        self.insights_list = QListWidget()
        self.insights_list.setStyleSheet("""
            QListWidget {
                background-color: #f5f5f5;
                border: 1px solid #ddd;
                border-radius: 4px;
            }
            QListWidget::item {
                padding: 8px;
                border-bottom: 1px solid #eee;
            }
            QListWidget::item:selected {
                background-color: #e3f2fd;
            }
        """)
        layout.addWidget(self.insights_list)

        # Controls
        control_layout = QHBoxLayout()
        refresh_btn = QPushButton("🔄 Refresh Insights")
        refresh_btn.clicked.connect(self.refresh_insights)
        control_layout.addWidget(refresh_btn)

        clear_btn = QPushButton("Clear")
        clear_btn.clicked.connect(self.insights_list.clear)
        control_layout.addWidget(clear_btn)

        control_layout.addStretch()
        layout.addLayout(control_layout)

    def setup_actions_tab(self):
        """Setup action items display tab"""
        layout = QVBoxLayout(self.actions_tab)

        header = QLabel("Action Items")
        header_font = QFont()
        header_font.setBold(True)
        header.setFont(header_font)
        layout.addWidget(header)

        self.actions_list = QListWidget()
        self.actions_list.setStyleSheet("""
            QListWidget {
                background-color: #f5f5f5;
                border: 1px solid #ddd;
                border-radius: 4px;
            }
            QListWidget::item {
                padding: 10px;
                border-bottom: 1px solid #eee;
            }
            QListWidget::item:selected {
                background-color: #f0f4c3;
            }
        """)
        layout.addWidget(self.actions_list)

        # Controls
        control_layout = QHBoxLayout()
        extract_btn = QPushButton("📋 Extract Action Items")
        extract_btn.clicked.connect(self.extract_actions)
        control_layout.addWidget(extract_btn)

        mark_done_btn = QPushButton("✓ Mark Selected as Done")
        mark_done_btn.clicked.connect(self.mark_action_done)
        control_layout.addWidget(mark_done_btn)

        control_layout.addStretch()
        layout.addLayout(control_layout)

    def setup_summary_tab(self):
        """Setup meeting summary tab"""
        layout = QVBoxLayout(self.summary_tab)

        header = QLabel("Meeting Summary")
        header_font = QFont()
        header_font.setBold(True)
        header.setFont(header_font)
        layout.addWidget(header)

        self.summary_display = QTextEdit()
        self.summary_display.setReadOnly(True)
        self.summary_display.setFont(QFont("Segoe UI", 11))
        self.summary_display.setStyleSheet("""
            QTextEdit {
                background-color: #f5f5f5;
                border: 1px solid #ddd;
                border-radius: 4px;
                padding: 12px;
                line-height: 1.6;
            }
        """)
        layout.addWidget(self.summary_display)

        # Controls
        control_layout = QHBoxLayout()
        generate_btn = QPushButton("📝 Generate Summary")
        generate_btn.clicked.connect(self.generate_summary)
        control_layout.addWidget(generate_btn)

        control_layout.addStretch()
        layout.addLayout(control_layout)

    def setup_kb_tab(self):
        """Setup knowledge base browser tab"""
        layout = QVBoxLayout(self.kb_tab)

        header = QLabel("Knowledge Base Documents")
        header_font = QFont()
        header_font.setBold(True)
        header.setFont(header_font)
        layout.addWidget(header)

        # Search bar
        search_layout = QHBoxLayout()
        search_layout.addWidget(QLabel("Search:"))
        self.kb_search = QLineEdit()
        self.kb_search.setPlaceholderText("Enter search query...")
        search_layout.addWidget(self.kb_search)

        search_btn = QPushButton("🔍 Search")
        search_btn.clicked.connect(self.search_knowledge_base)
        search_layout.addWidget(search_btn)

        layout.addLayout(search_layout)

        # Results display
        self.kb_results = QListWidget()
        self.kb_results.setStyleSheet("""
            QListWidget {
                background-color: #f5f5f5;
                border: 1px solid #ddd;
                border-radius: 4px;
            }
            QListWidget::item {
                padding: 8px;
                border-bottom: 1px solid #eee;
            }
        """)
        layout.addWidget(self.kb_results)

        # Doc count
        self.kb_status = QLabel("Documents loaded: 0")
        layout.addWidget(self.kb_status)

    def setup_tray(self):
        """Setup system tray icon"""
        self.tray_icon = QSystemTrayIcon(self)

        # Tray menu
        tray_menu = QMenu()
        show_action = tray_menu.addAction("Show")
        show_action.triggered.connect(self.showNormal)
        hide_action = tray_menu.addAction("Hide")
        hide_action.triggered.connect(self.hide)
        tray_menu.addSeparator()
        exit_action = tray_menu.addAction("Exit")
        exit_action.triggered.connect(self.quit_app)

        self.tray_icon.setContextMenu(tray_menu)
        self.tray_icon.show()

    def apply_stylesheet(self):
        """Apply modern stylesheet"""
        stylesheet = """
            QMainWindow {
                background-color: #ffffff;
            }
            QPushButton {
                background-color: #007bff;
                color: white;
                border: none;
                border-radius: 4px;
                padding: 8px 12px;
                font-weight: bold;
                font-size: 11px;
            }
            QPushButton:hover {
                background-color: #0056b3;
            }
            QPushButton:pressed {
                background-color: #003d82;
            }
            QPushButton:disabled {
                background-color: #cccccc;
                color: #999999;
            }
            QTabWidget::pane {
                border: 1px solid #ddd;
            }
            QTabBar::tab {
                background-color: #f0f0f0;
                color: #333;
                padding: 8px 16px;
                margin-right: 2px;
                border-radius: 4px 4px 0 0;
            }
            QTabBar::tab:selected {
                background-color: #007bff;
                color: white;
            }
            QLabel {
                color: #333;
            }
            QLineEdit, QSpinBox, QComboBox {
                border: 1px solid #ddd;
                border-radius: 4px;
                padding: 6px;
                background-color: white;
                color: #333;
            }
            QLineEdit:focus, QSpinBox:focus, QComboBox:focus {
                border: 2px solid #007bff;
            }
        """
        self.setStyleSheet(stylesheet)

    def start_meeting(self):
        """Start a new meeting"""
        if self.meeting_active:
            QMessageBox.warning(self, "Error", "Meeting already in progress")
            return

        self.meeting_active = True
        self.start_button.setEnabled(False)
        self.stop_button.setEnabled(True)
        self.pause_button.setEnabled(True)

        self.status_label.setText("Status: Recording...")
        self.status_label.setStyleSheet("color: #dc3545; font-weight: bold;")
        self.status_bar.showMessage("Meeting in progress - listening for audio...")

        # Start transcription in assistant
        self.assistant.start_meeting()

        # Clear previous data
        self.transcript_display.clear()
        self.insights_list.clear()
        self.actions_list.clear()
        self.summary_display.clear()

    def end_meeting(self):
        """End the current meeting"""
        if not self.meeting_active:
            return

        self.meeting_active = False
        self.start_button.setEnabled(True)
        self.stop_button.setEnabled(False)
        self.pause_button.setEnabled(False)

        self.status_label.setText("Status: Processing...")
        self.status_label.setStyleSheet("color: #ffc107; font-weight: bold;")

        # Stop transcription and generate outputs
        self.assistant.end_meeting()

        # Display results
        self.update_transcript_display()
        self.extract_actions()
        self.generate_summary()

        self.status_label.setText("Status: Ready")
        self.status_label.setStyleSheet("color: #28a745; font-weight: bold;")
        self.status_bar.showMessage("Meeting ended. Results available above.")

        QMessageBox.information(self, "Meeting Ended", "Meeting has been saved and processed.")

    def update_transcript_display(self):
        """Update transcript display from assistant"""
        transcript = self.assistant.current_transcript
        self.transcript_display.setText(transcript)

        word_count = len(transcript.split())
        self.transcript_count_label.setText(f"Transcript: {word_count} words")

    def clear_transcript(self):
        """Clear transcript display"""
        self.transcript_display.clear()

    def copy_transcript(self):
        """Copy transcript to clipboard"""
        import subprocess
        text = self.transcript_display.toPlainText()
        if text:
            QApplication.clipboard().setText(text)
            self.status_bar.showMessage("Transcript copied to clipboard")

    def refresh_insights(self):
        """Refresh insights from current transcript"""
        if self.meeting_active:
            insights = self.assistant.process_transcript_segment()
            if insights:
                item = QListWidget().insertItem(0, insights)
                self.insights_list.insertItem(0, insights)
                self.status_bar.showMessage("Insights refreshed")

    def extract_actions(self):
        """Extract action items"""
        actions_text = self.assistant.extract_action_items()
        if actions_text:
            self.actions_list.clear()
            for line in actions_text.split('\n'):
                if line.strip():
                    self.actions_list.addItem(line.strip())
            self.actions_count_label.setText(f"Action Items: {self.actions_list.count()}")

    def mark_action_done(self):
        """Mark selected action as done"""
        current_item = self.actions_list.currentItem()
        if current_item:
            row = self.actions_list.row(current_item)
            text = current_item.text()
            if not text.startswith("✓"):
                current_item.setText(f"✓ {text}")
                self.status_bar.showMessage("Action marked as complete")

    def generate_summary(self):
        """Generate meeting summary"""
        summary = self.assistant.get_meeting_summary()
        if summary:
            self.summary_display.setText(summary)
            self.status_bar.showMessage("Summary generated")

    def search_knowledge_base(self):
        """Search knowledge base"""
        query = self.kb_search.text()
        if not query:
            self.status_bar.showMessage("Enter a search query")
            return

        results = self.assistant.rag_engine.search(query, num_results=5)
        self.kb_results.clear()

        for result in results:
            item_text = f"Source: {result['source']}\n{result['content'][:100]}..."
            self.kb_results.addItem(item_text)

        self.status_bar.showMessage(f"Found {len(results)} results")

    def export_meeting(self):
        """Export meeting record"""
        filename = f"meeting_record_{QDate.currentDate().toString('yyyy-MM-dd_hhmm')}.txt"
        self.assistant.save_meeting_record(filename)
        QMessageBox.information(self, "Export Successful", f"Meeting saved to {filename}")

    def open_settings(self):
        """Open settings dialog"""
        settings_dialog = SettingsDialog(self)
        settings_dialog.exec()

    def update_status(self):
        """Update status labels"""
        if self.meeting_active:
            word_count = len(self.assistant.current_transcript.split())
            self.transcript_count_label.setText(f"Transcript: {word_count} words")

    def quit_app(self):
        """Quit application"""
        if self.meeting_active:
            reply = QMessageBox.question(self, "Confirm Exit",
                                        "Meeting in progress. Exit anyway?",
                                        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if reply == QMessageBox.StandardButton.No:
                return

        self.assistant.end_meeting()
        QApplication.quit()

    def closeEvent(self, event):
        """Handle window close"""
        if self.tray_icon.isVisible():
            self.hide()
            event.ignore()
        else:
            self.quit_app()


class SettingsDialog(QDialog):
    """Settings configuration dialog"""

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("ContextLink AI - Settings")
        self.setGeometry(200, 200, 500, 400)
        self.init_ui()

    def init_ui(self):
        """Initialize settings UI"""
        layout = QVBoxLayout()

        # General settings
        general_label = QLabel("General Settings")
        general_font = QFont()
        general_font.setBold(True)
        general_label.setFont(general_font)
        layout.addWidget(general_label)

        layout.addWidget(QLabel("API Key:"))
        self.api_key_input = QLineEdit()
        self.api_key_input.setEchoMode(QLineEdit.EchoMode.Password)
        self.api_key_input.setPlaceholderText("Enter OpenRouter API key")
        layout.addWidget(self.api_key_input)

        layout.addWidget(QLabel("Default Model:"))
        self.model_combo = QComboBox()
        self.model_combo.addItems([
            "openai/gpt-3.5-turbo",
            "openai/gpt-4",
            "anthropic/claude-3-sonnet",
            "meta-llama/llama-2-70b-chat"
        ])
        layout.addWidget(self.model_combo)

        layout.addSpacing(10)

        # Audio settings
        audio_label = QLabel("Audio Settings")
        audio_label.setFont(general_font)
        layout.addWidget(audio_label)

        layout.addWidget(QLabel("Transcription Model:"))
        self.transcription_model = QComboBox()
        self.transcription_model.addItems(["tiny", "small", "base", "medium", "large"])
        self.transcription_model.setCurrentText("base")
        layout.addWidget(self.transcription_model)

        self.auto_save_checkbox = QCheckBox("Auto-save meeting records")
        self.auto_save_checkbox.setChecked(True)
        layout.addWidget(self.auto_save_checkbox)

        layout.addSpacing(10)

        # Buttons
        button_layout = QHBoxLayout()
        save_btn = QPushButton("Save Settings")
        save_btn.clicked.connect(self.accept)
        button_layout.addWidget(save_btn)

        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        button_layout.addWidget(cancel_btn)

        layout.addStretch()
        layout.addLayout(button_layout)

        self.setLayout(layout)


def main():
    """Main application entry point"""
    app = QApplication(sys.argv)

    # Create and show main window
    window = ContextLinkUI()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()
