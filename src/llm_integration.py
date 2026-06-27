"""
LLM Integration for ContextLink AI
Handles communication with OpenRouter API for intelligent responses
"""

from typing import List, Optional
import requests
import json
from config.config import (
    OPENROUTER_API_KEY,
    OPENROUTER_BASE_URL,
    SYSTEM_PROMPT,
    DEBUG
)


class LLMIntegration:
    """Handles LLM inference via OpenRouter API"""

    def __init__(self, api_key: Optional[str] = None, model: str = "openai/gpt-3.5-turbo"):
        """
        Initialize LLM integration

        Args:
            api_key: OpenRouter API key (uses env var if not provided)
            model: Model to use for inference
        """
        self.api_key = api_key or OPENROUTER_API_KEY
        self.model = model
        self.base_url = OPENROUTER_BASE_URL
        self.headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

        if not self.api_key:
            print("⚠ OpenRouter API key not configured. Set OPENROUTER_API_KEY env variable.")

    def generate_insights(
        self,
        transcript: str,
        context_documents: List[str],
        max_tokens: int = 300
    ) -> Optional[str]:
        """
        Generate insights based on transcript and context

        Args:
            transcript: Current meeting transcript
            context_documents: Relevant documents from RAG
            max_tokens: Maximum tokens in response

        Returns:
            Generated insight or None if error
        """
        if not self.api_key:
            return "API key not configured"

        # Build context string
        context_str = "\n".join([f"- {doc}" for doc in context_documents])

        # Construct prompt
        prompt = f"""Based on this meeting transcript and the knowledge base, provide insights:

KNOWLEDGE BASE:
{context_str}

TRANSCRIPT:
{transcript}

Provide:
1. Key technical terms mentioned (with 1-line definition)
2. Action items identified
3. Relevant documentation references"""

        try:
            response = requests.post(
                f"{self.base_url}/chat/completions",
                headers=self.headers,
                json={
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": prompt}
                    ],
                    "temperature": 0.7,
                    "max_tokens": max_tokens,
                }
            )

            if response.status_code == 200:
                result = response.json()
                return result['choices'][0]['message']['content']
            else:
                error_msg = f"API Error {response.status_code}"
                if DEBUG:
                    print(f"✗ {error_msg}: {response.text}")
                return error_msg

        except Exception as e:
            print(f"✗ LLM Error: {e}")
            return None

    def extract_action_items(self, transcript: str, max_tokens: int = 200) -> Optional[str]:
        """
        Extract action items from transcript

        Args:
            transcript: Meeting transcript
            max_tokens: Maximum tokens in response

        Returns:
            List of action items or None
        """
        if not self.api_key:
            return "API key not configured"

        prompt = f"""From this meeting transcript, extract ONLY action items as bullet points:

{transcript}

Format:
- [Owner]: Action description
- [Owner]: Action description

Only include clear, specific action items. If none found, respond with "No action items identified"."""

        try:
            response = requests.post(
                f"{self.base_url}/chat/completions",
                headers=self.headers,
                json={
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": "You are an expert at identifying action items from meetings."},
                        {"role": "user", "content": prompt}
                    ],
                    "temperature": 0.5,
                    "max_tokens": max_tokens,
                }
            )

            if response.status_code == 200:
                result = response.json()
                return result['choices'][0]['message']['content']
            else:
                return f"Error: {response.status_code}"

        except Exception as e:
            print(f"✗ Action item extraction error: {e}")
            return None

    def summarize_meeting(self, transcript: str, max_tokens: int = 500) -> Optional[str]:
        """
        Generate a concise meeting summary

        Args:
            transcript: Full meeting transcript
            max_tokens: Maximum tokens in response

        Returns:
            Meeting summary or None
        """
        if not self.api_key:
            return "API key not configured"

        prompt = f"""Provide a professional 3-4 sentence summary of this meeting:

{transcript}"""

        try:
            response = requests.post(
                f"{self.base_url}/chat/completions",
                headers=self.headers,
                json={
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": "You are a professional meeting summarizer."},
                        {"role": "user", "content": prompt}
                    ],
                    "temperature": 0.5,
                    "max_tokens": max_tokens,
                }
            )

            if response.status_code == 200:
                result = response.json()
                return result['choices'][0]['message']['content']
            else:
                return f"Error: {response.status_code}"

        except Exception as e:
            print(f"✗ Summarization error: {e}")
            return None


def demo_llm_integration():
    """Demo LLM integration (requires API key)"""
    print("\n--- ContextLink AI LLM Integration Demo ---")

    llm = LLMIntegration()

    if not llm.api_key:
        print("⚠ Demo skipped: OpenRouter API key not configured")
        print("  Set OPENROUTER_API_KEY environment variable to enable")
        return

    # Sample transcript and context
    sample_transcript = "John mentioned the API response time has increased. Sarah suggested optimizing the database queries. Action: John will investigate by Friday."

    sample_context = [
        "API performance benchmark: Target < 200ms response time",
        "Database optimization: Use connection pooling and query caching",
        "Performance monitoring: Use Prometheus for metrics"
    ]

    print("\nGenerating insights...")
    insights = llm.generate_insights(sample_transcript, sample_context)
    print(f"Insights:\n{insights}\n")

    print("Extracting action items...")
    actions = llm.extract_action_items(sample_transcript)
    print(f"Action Items:\n{actions}\n")

    print("Summarizing meeting...")
    summary = llm.summarize_meeting(sample_transcript)
    print(f"Summary:\n{summary}")


if __name__ == "__main__":
    demo_llm_integration()
