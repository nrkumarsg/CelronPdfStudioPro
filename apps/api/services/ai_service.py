from __future__ import annotations

import re
from collections import Counter
from datetime import datetime, timezone
from uuid import uuid4

from ..config import get_settings
from ..models import AIChatRequest, AIChatResponse, AIIndexRequest, Citation, CitationPageReference, ProcessingJob
from ..store import store
from .document_service import DocumentService


STOP_WORDS = {
    "the", "and", "for", "with", "that", "this", "from", "into", "about", "your", "their", "have",
    "will", "what", "when", "where", "which", "there", "would", "could", "should", "summarize", "summary",
    "document", "please", "show", "tell", "page", "pages", "pdf", "agreement", "contract",
}


class AIService:
    def __init__(self) -> None:
        self.settings = get_settings()
        self.document_service = DocumentService()

    def queue_index(self, request: AIIndexRequest) -> ProcessingJob:
        self.document_service.get_document(request.document_id)
        job = ProcessingJob(
            id=f"job-{uuid4().hex[:10]}",
            type="ai-index",
            status="completed",
            message=f"AI indexing completed for {request.document_id}.",
            created_at=datetime.now(timezone.utc),
            document_id=request.document_id,
        )
        store.jobs[job.id] = job
        store.save()
        return job

    def chat(self, request: AIChatRequest) -> AIChatResponse:
        if not request.document_id:
            return AIChatResponse(
                answer="Choose an uploaded PDF first so the assistant can answer from document text.",
                citations=[],
            )

        page_text = self.document_service.get_document_text(request.document_id)
        relevant_pages = self._rank_pages(request.prompt, page_text)
        citations: list[Citation] = []
        snippets: list[str] = []

        for page_number, page_body in relevant_pages[:3]:
            snippet = self._best_snippet(page_body)
            citations.append(
                Citation(
                    label=f"Page {page_number}",
                    page_reference=CitationPageReference(page=page_number, snippet=snippet),
                )
            )
            snippets.append(f"Page {page_number}: {snippet}")

        if not snippets:
            answer = "I could not find extractable text in this PDF yet. If it is scanned, OCR support will be needed for better answers."
        elif self._looks_like_summary_prompt(request.prompt):
            answer = "Here is a document-grounded summary: " + " ".join(snippets)
        else:
            answer = "I found the most relevant passages: " + " ".join(snippets)

        return AIChatResponse(answer=answer, citations=citations)

    def _rank_pages(self, prompt: str, page_text: list[str]) -> list[tuple[int, str]]:
        keywords = self._extract_keywords(prompt)
        scored_pages: list[tuple[int, int, str]] = []

        for index, raw_text in enumerate(page_text, start=1):
            normalized_text = " ".join(raw_text.split())
            if not normalized_text:
                continue

            lower_text = normalized_text.lower()
            score = sum(lower_text.count(keyword) for keyword in keywords)
            if not keywords:
                score = 1
            if score > 0:
                scored_pages.append((index, score, normalized_text))

        scored_pages.sort(key=lambda item: (-item[1], item[0]))
        return [(page_number, text) for page_number, _, text in scored_pages]

    def _extract_keywords(self, prompt: str) -> list[str]:
        words = re.findall(r"[a-zA-Z]{4,}", prompt.lower())
        counts = Counter(word for word in words if word not in STOP_WORDS)
        return [word for word, _ in counts.most_common(8)]

    def _best_snippet(self, text: str) -> str:
        sentences = re.split(r"(?<=[.!?])\s+", text)
        for sentence in sentences:
            cleaned = sentence.strip()
            if len(cleaned) >= 40:
                return cleaned[:240]
        return text[:240]

    def _looks_like_summary_prompt(self, prompt: str) -> bool:
        prompt_lower = prompt.lower()
        return any(keyword in prompt_lower for keyword in ["summary", "summarize", "overview", "key points"])
