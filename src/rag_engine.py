"""
RAG Engine for ContextLink AI
Manages document loading, indexing, and semantic search
"""

import os
from pathlib import Path
from typing import List, Optional
import chromadb
from chromadb.config import Settings


class RAGEngine:
    """Handles document loading and semantic search using ChromaDB"""

    def __init__(self, docs_path: str, collection_name: str = "contextlink_docs"):
        """
        Initialize RAG engine with a documents directory

        Args:
            docs_path: Path to directory containing PDFs and text files
            collection_name: Name of ChromaDB collection
        """
        self.docs_path = Path(docs_path)
        self.collection_name = collection_name

        # Initialize ChromaDB client (in-memory for now, can switch to persistent)
        try:
            # Try new ChromaDB API (0.4+)
            self.client = chromadb.EphemeralClient()
        except AttributeError:
            # Fallback to old API
            self.client = chromadb.Client(Settings(
                chroma_db_impl="duckdb",
                persist_directory=".chroma_db",
                anonymized_telemetry=False
            ))

        self.collection = None
        self._initialize_collection()

    def _initialize_collection(self):
        """Create or retrieve ChromaDB collection"""
        try:
            self.collection = self.client.get_collection(self.collection_name)
            print(f"✓ Loaded existing collection: {self.collection_name}")
        except Exception:
            # Collection doesn't exist, create it
            self.collection = self.client.create_collection(self.collection_name)
            print(f"✓ Created new collection: {self.collection_name}")

    def load_documents(self):
        """Load all documents from the docs directory"""
        if not self.docs_path.exists():
            print(f"⚠ Docs path not found: {self.docs_path}")
            return 0

        doc_count = 0

        # Load text files
        for txt_file in self.docs_path.glob("*.txt"):
            self._load_text_file(txt_file)
            doc_count += 1

        # Load markdown files
        for md_file in self.docs_path.glob("*.md"):
            self._load_text_file(md_file)
            doc_count += 1

        # Note: PDF support would require PyPDF2 or pdfplumber
        # For MVP, focus on text and markdown

        print(f"✓ Loaded {doc_count} documents")
        return doc_count

    def _load_text_file(self, file_path: Path):
        """Load a single text/markdown file into the collection"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()

            # Split into chunks (simple approach - can be refined)
            chunks = self._chunk_content(content, file_path.name)

            for chunk_id, chunk_text in enumerate(chunks):
                doc_id = f"{file_path.name}_{chunk_id}"
                self.collection.add(
                    ids=[doc_id],
                    documents=[chunk_text],
                    metadatas=[{"source": str(file_path), "chunk": chunk_id}]
                )
        except Exception as e:
            print(f"✗ Error loading {file_path}: {e}")

    def _chunk_content(self, content: str, source_name: str, chunk_size: int = 500) -> List[str]:
        """
        Split document into chunks for embedding

        Args:
            content: Full document content
            source_name: Name of source file (for tracking)
            chunk_size: Number of characters per chunk

        Returns:
            List of content chunks
        """
        chunks = []
        words = content.split()
        current_chunk = []
        current_length = 0

        for word in words:
            current_chunk.append(word)
            current_length += len(word) + 1

            if current_length > chunk_size:
                chunks.append(" ".join(current_chunk))
                current_chunk = []
                current_length = 0

        if current_chunk:
            chunks.append(" ".join(current_chunk))

        return chunks

    def search(self, query: str, num_results: int = 5) -> List[dict]:
        """
        Search the knowledge base for relevant documents

        Args:
            query: Search query
            num_results: Number of results to return

        Returns:
            List of relevant document chunks with metadata
        """
        if not self.collection:
            return []

        try:
            results = self.collection.query(
                query_texts=[query],
                n_results=num_results
            )

            # Format results
            formatted_results = []
            if results and results.get('documents'):
                for i, doc in enumerate(results['documents'][0]):
                    formatted_results.append({
                        'content': doc,
                        'source': results['metadatas'][0][i].get('source', 'Unknown'),
                        'distance': results['distances'][0][i] if results.get('distances') else None
                    })

            return formatted_results
        except Exception as e:
            print(f"✗ Search error: {e}")
            return []

    def clear_collection(self):
        """Clear all documents from the collection"""
        try:
            self.client.delete_collection(self.collection_name)
            self._initialize_collection()
            print(f"✓ Cleared collection: {self.collection_name}")
        except Exception as e:
            print(f"✗ Error clearing collection: {e}")


def demo_rag_engine():
    """Quick demo of RAG engine functionality"""
    # Create sample documents
    docs_dir = Path("./docs")
    docs_dir.mkdir(exist_ok=True)

    # Create sample files
    sample_docs = {
        "project_guidelines.txt": """
        Project Guidelines for ContextLink AI:
        1. All features must prioritize user privacy
        2. Audio data should not be sent to external servers
        3. Use only local LLM inference when possible
        4. UI must be non-intrusive and always dismissible
        5. Meetings should be transcribed locally using faster-whisper
        """,
        "technical_spec.txt": """
        Technical Specifications:
        - Python 3.9+
        - faster-whisper for real-time transcription
        - ChromaDB for local RAG storage
        - OpenRouter API for LLM inference (optional)
        - PyQt6 or PySimpleGUI for UI overlay
        - System audio capture via pyaudio
        """
    }

    for filename, content in sample_docs.items():
        with open(docs_dir / filename, 'w') as f:
            f.write(content)

    # Initialize and test RAG engine
    rag = RAGEngine("./docs")
    rag.load_documents()

    # Test search
    print("\n--- Testing RAG Search ---")
    test_queries = [
        "What are the privacy requirements?",
        "What technology stack should be used?",
        "How should audio be handled?"
    ]

    for query in test_queries:
        print(f"\nQuery: {query}")
        results = rag.search(query, num_results=2)
        for i, result in enumerate(results, 1):
            print(f"  Result {i}: {result['content'][:100]}...")
            print(f"  Source: {result['source']}")


if __name__ == "__main__":
    demo_rag_engine()
