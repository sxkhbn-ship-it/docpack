"""Typed data models for docpack."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass(slots=True)
class PackOptions:
    """Configuration options for cleaning, packing, and chunking documents."""

    clean: bool = True
    strip_headers_footers: bool = True
    heal_line_breaks: bool = True
    include_metadata: bool = True
    max_tokens: int | None = None
    output_format: str = "markdown"  # "markdown" | "json" | "xml"
    recursive: bool = True
    max_file_size_mb: float = 50.0


@dataclass(slots=True)
class DocumentResult:
    """Result of parsing and cleaning a single document."""

    path: str
    relative_path: str
    file_type: str
    markdown: str
    raw_tokens: int
    clean_tokens: int
    page_count: int | None = None
    warnings: list[str] = field(default_factory=list)

    @property
    def tokens_saved(self) -> int:
        return max(0, self.raw_tokens - self.clean_tokens)

    @property
    def reduction_pct(self) -> float:
        if self.raw_tokens <= 0:
            return 0.0
        return round((self.tokens_saved / self.raw_tokens) * 100.0, 2)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["tokens_saved"] = self.tokens_saved
        data["reduction_pct"] = self.reduction_pct
        return data


@dataclass(slots=True)
class ChunkResult:
    """A single token-budgeted output chunk."""

    index: int
    total_chunks: int
    tokens: int
    content: str
    source_files: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(slots=True)
class PackResult:
    """Aggregated result of packing one or more documents."""

    documents: list[DocumentResult]
    chunks: list[ChunkResult]
    output_format: str
    skipped_files: list[dict[str, str]] = field(default_factory=list)

    @property
    def total_raw_tokens(self) -> int:
        return sum(doc.raw_tokens for doc in self.documents)

    @property
    def total_clean_tokens(self) -> int:
        return sum(doc.clean_tokens for doc in self.documents)

    @property
    def total_tokens_saved(self) -> int:
        return max(0, self.total_raw_tokens - self.total_clean_tokens)

    @property
    def reduction_pct(self) -> float:
        if self.total_raw_tokens <= 0:
            return 0.0
        return round((self.total_tokens_saved / self.total_raw_tokens) * 100.0, 2)

    def to_dict(self) -> dict[str, Any]:
        return {
            "output_format": self.output_format,
            "file_count": len(self.documents),
            "chunk_count": len(self.chunks),
            "total_raw_tokens": self.total_raw_tokens,
            "total_clean_tokens": self.total_clean_tokens,
            "total_tokens_saved": self.total_tokens_saved,
            "reduction_pct": self.reduction_pct,
            "skipped_files": self.skipped_files,
            "documents": [doc.to_dict() for doc in self.documents],
            "chunks": [chunk.to_dict() for chunk in self.chunks],
        }
