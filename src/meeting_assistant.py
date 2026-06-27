"""
ContextLink AI - Main Meeting Assistant Orchestrator
Coordinates RAG engine, transcription, and LLM inference
"""

import sys
from pathlib import Path
from typing import Optional

# Add src to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from rag_engine import RAGEngine
from transcription_engine import TranscriptionEngine
from llm_integration import LLMIntegration
from config.config import DOCS_PATH, RAG_SEARCH_RESULTS


class MeetingAssistant:
    """Orchestrates all components for real-time meeting intelligence"""

    def __init__(self, docs_path: str = str(DOCS_PATH)):
        """
        Initialize the meeting assistant

        Args:
            docs_path: Path to documents directory
        """
        print("🚀 Initializing ContextLink AI Meeting Assistant...\n")

        # Initialize components
        self.rag_engine = RAGEngine(docs_path)
        self.transcription_engine = TranscriptionEngine()
        self.llm = LLMIntegration()

        self.current_transcript = ""
        self.last_processed_index = 0

        print("✓ All components initialized\n")

    def load_knowledge_base(self) -> int:
        """
        Load documents into RAG engine

        Returns:
            Number of documents loaded
        """
        print("📚 Loading knowledge base...")
        count = self.rag_engine.load_documents()
        print(f"✓ Knowledge base ready with {count} documents\n")
        return count

    def on_new_transcript(self, new_text: str):
        """
        Callback when new transcript segment is available

        Args:
            new_text: New transcribed text
        """
        self.current_transcript += " " + new_text

        # Process every ~500 words
        words = self.current_transcript.split()
        if len(words) - self.last_processed_index > 500:
            self.process_transcript_segment()
            self.last_processed_index = len(words)

    def process_transcript_segment(self) -> Optional[str]:
        """
        Process current transcript segment for insights

        Returns:
            Generated insights or None
        """
        if not self.current_transcript.strip():
            return None

        print("\n⏳ Generating insights...")

        # Search for relevant context
        search_results = self.rag_engine.search(
            self.current_transcript,
            num_results=RAG_SEARCH_RESULTS
        )

        context_docs = [r['content'] for r in search_results]

        # Generate insights
        insights = self.llm.generate_insights(
            self.current_transcript,
            context_docs
        )

        if insights:
            print(f"\n💡 Insights:\n{insights}\n")
            return insights

        return None

    def extract_action_items(self) -> Optional[str]:
        """
        Extract action items from the meeting

        Returns:
            Formatted action items
        """
        if not self.current_transcript.strip():
            return None

        print("\n⏳ Extracting action items...")
        actions = self.llm.extract_action_items(self.current_transcript)

        if actions:
            print(f"\n✅ Action Items:\n{actions}\n")
            return actions

        return None

    def get_meeting_summary(self) -> Optional[str]:
        """
        Get a summary of the meeting

        Returns:
            Meeting summary
        """
        if not self.current_transcript.strip():
            return None

        print("\n⏳ Generating meeting summary...")
        summary = self.llm.summarize_meeting(self.current_transcript)

        if summary:
            print(f"\n📋 Summary:\n{summary}\n")
            return summary

        return None

    def save_meeting_record(self, filename: str = "meeting_record.txt"):
        """
        Save full meeting record

        Args:
            filename: Output filename
        """
        try:
            with open(filename, 'w') as f:
                f.write("=== CONTEXTLINK AI MEETING RECORD ===\n\n")
                f.write("TRANSCRIPT:\n")
                f.write(self.current_transcript)
                f.write("\n\n")

                f.write("ACTION ITEMS:\n")
                actions = self.llm.extract_action_items(self.current_transcript)
                f.write(actions or "No action items")
                f.write("\n\n")

                f.write("SUMMARY:\n")
                summary = self.llm.summarize_meeting(self.current_transcript)
                f.write(summary or "No summary available")

            print(f"✓ Meeting record saved to {filename}")
        except Exception as e:
            print(f"✗ Error saving meeting record: {e}")

    def start_meeting(self):
        """Start listening for the meeting"""
        print("🎤 Starting meeting assistant...\n")
        self.transcription_engine.start_recording(callback=self.on_new_transcript)

    def end_meeting(self):
        """End the meeting and generate final report"""
        print("\n⏹ Ending meeting...\n")
        self.transcription_engine.stop_recording()

        # Generate final outputs
        self.extract_action_items()
        self.get_meeting_summary()
        self.save_meeting_record()

        print("\n✓ Meeting ended. Records saved.")

    def print_status(self):
        """Print current status"""
        print("\n--- ContextLink AI Status ---")
        print(f"Transcript length: {len(self.current_transcript)} characters")
        print(f"Words: {len(self.current_transcript.split())}")
        print(f"RAG Engine: {'Ready' if self.rag_engine.collection else 'Not initialized'}")
        print(f"LLM Engine: {'Connected' if self.llm.api_key else 'Not configured'}")
        print()


def demo_meeting_assistant():
    """Demo the meeting assistant with sample data"""
    print("\n=== ContextLink AI - Meeting Assistant Demo ===\n")

    # Initialize
    assistant = MeetingAssistant()
    assistant.load_knowledge_base()

    # Simulate a meeting transcript
    print("📝 Simulating meeting transcript...\n")

    sample_segments = [
        "Let's discuss the API performance issue that's been affecting our users.",
        "The response times have increased from 150ms to 400ms in the last week.",
        "Sarah, can you look at the database query optimization?",
        "John mentioned that we should implement caching for frequently accessed endpoints.",
        "I'll investigate the database queries by Friday and implement connection pooling.",
        "Also, we need better monitoring. Let's set up Prometheus to track these metrics.",
    ]

    # Process segments
    for segment in sample_segments:
        print(f"[Transcribed]: {segment}")
        assistant.on_new_transcript(segment)

    # Generate final outputs
    print("\n\n--- Meeting Complete ---")
    assistant.extract_action_items()
    assistant.get_meeting_summary()
    assistant.save_meeting_record("demo_meeting_record.txt")


if __name__ == "__main__":
    demo_meeting_assistant()
