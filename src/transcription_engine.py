"""
Real-time Transcription Engine for ContextLink AI
Uses faster-whisper for low-latency speech-to-text
"""

import threading
import queue
from typing import Callable, Optional
from pathlib import Path
import sys

try:
    from faster_whisper import WhisperModel
except ImportError:
    print("⚠ faster-whisper not installed. Install with: pip install faster-whisper")
    WhisperModel = None

try:
    import pyaudio
except ImportError:
    print("⚠ pyaudio not installed. Install with: pip install pyaudio")
    pyaudio = None

import numpy as np
from config.config import WHISPER_MODEL, AUDIO_SAMPLE_RATE, AUDIO_CHUNK_SIZE


class TranscriptionEngine:
    """Handles real-time audio transcription using faster-whisper"""

    def __init__(self, model_size: str = WHISPER_MODEL, language: str = "en"):
        """
        Initialize transcription engine

        Args:
            model_size: Whisper model size (tiny, small, base, medium, large)
            language: Language code (e.g., 'en' for English)
        """
        self.model_size = model_size
        self.language = language
        self.model = None
        self.is_running = False
        self.audio_queue = queue.Queue()
        self.transcript_queue = queue.Queue()
        self.transcript = ""

        try:
            if WhisperModel:
                self.model = WhisperModel(model_size, device="cpu", compute_type="int8")
                print(f"✓ Loaded Whisper model: {model_size}")
        except Exception as e:
            print(f"✗ Error loading Whisper model: {e}")

    def start_recording(self, callback: Optional[Callable] = None):
        """
        Start recording audio from system input

        Args:
            callback: Optional callback function for transcript updates
        """
        if not pyaudio:
            print("✗ PyAudio not available. Cannot record audio.")
            return

        self.is_running = True
        self.callback = callback

        # Start audio capture thread
        audio_thread = threading.Thread(target=self._capture_audio, daemon=True)
        audio_thread.start()

        # Start transcription thread
        transcribe_thread = threading.Thread(target=self._transcribe_audio, daemon=True)
        transcribe_thread.start()

        print("✓ Recording started")

    def _capture_audio(self):
        """Capture audio from system input"""
        try:
            p = pyaudio.PyAudio()
            stream = p.open(
                format=pyaudio.paFloat32,
                channels=1,
                rate=AUDIO_SAMPLE_RATE,
                input=True,
                frames_per_buffer=AUDIO_CHUNK_SIZE
            )

            print("✓ Audio stream opened")

            while self.is_running:
                try:
                    data = stream.read(AUDIO_CHUNK_SIZE, exception_on_overflow=False)
                    audio_chunk = np.frombuffer(data, dtype=np.float32)
                    self.audio_queue.put(audio_chunk)
                except Exception as e:
                    print(f"✗ Audio capture error: {e}")

            stream.stop_stream()
            stream.close()
            p.terminate()
        except Exception as e:
            print(f"✗ Error in audio capture: {e}")

    def _transcribe_audio(self):
        """Process audio chunks and transcribe"""
        audio_buffer = []
        buffer_duration = 0  # Track duration for batching

        while self.is_running:
            try:
                # Collect audio chunks
                audio_chunk = self.audio_queue.get(timeout=1)
                audio_buffer.append(audio_chunk)
                buffer_duration += len(audio_chunk) / AUDIO_SAMPLE_RATE

                # Transcribe every ~5 seconds or when buffer is large
                if buffer_duration > 5:
                    self._process_buffer(audio_buffer)
                    audio_buffer = []
                    buffer_duration = 0

            except queue.Empty:
                continue
            except Exception as e:
                print(f"✗ Transcription error: {e}")

    def _process_buffer(self, audio_buffer: list):
        """Transcribe a buffer of audio chunks"""
        if not audio_buffer or not self.model:
            return

        try:
            # Concatenate audio chunks
            audio_data = np.concatenate(audio_buffer)

            # Transcribe
            segments, info = self.model.transcribe(
                audio_data,
                language=self.language,
                beam_size=5
            )

            # Extract and accumulate transcript
            for segment in segments:
                text = segment.text.strip()
                if text:
                    self.transcript += " " + text
                    self.transcript_queue.put(text)

                    # Call callback if provided
                    if self.callback:
                        self.callback(text)

        except Exception as e:
            print(f"✗ Error processing audio buffer: {e}")

    def stop_recording(self):
        """Stop recording and transcription"""
        self.is_running = False
        print("✓ Recording stopped")

    def get_transcript(self) -> str:
        """Get the current transcript"""
        return self.transcript

    def clear_transcript(self):
        """Clear the current transcript"""
        self.transcript = ""

    def save_transcript(self, filename: str):
        """Save transcript to file"""
        try:
            with open(filename, 'w') as f:
                f.write(self.transcript)
            print(f"✓ Transcript saved to {filename}")
        except Exception as e:
            print(f"✗ Error saving transcript: {e}")


def demo_transcription():
    """Demo transcription engine (requires microphone)"""
    print("\n--- ContextLink AI Transcription Engine Demo ---")
    print("Note: This requires a working microphone and faster-whisper installation")

    engine = TranscriptionEngine(model_size="tiny")

    def on_transcript_update(text):
        print(f"[Transcribed]: {text}")

    print("Starting 10-second recording... (Press Ctrl+C to stop)")
    engine.start_recording(callback=on_transcript_update)

    try:
        import time
        time.sleep(10)
    except KeyboardInterrupt:
        pass

    engine.stop_recording()

    print("\n--- Full Transcript ---")
    print(engine.get_transcript())

    # Save transcript
    engine.save_transcript("./output_transcript.txt")


if __name__ == "__main__":
    demo_transcription()
