"""Typed document-ingestion values."""

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True, slots=True)
class ValidatedUpload:
    """Upload proven to match a supported file signature."""

    filename: str
    media_type: str
    content: bytes
    size_bytes: int
    checksum_sha256: str


@dataclass(frozen=True, slots=True)
class TextBlock:
    """Normalized text with a stable location in the source document."""

    index: int
    text: str
    kind: Literal["page_text", "paragraph", "table_row"]
    page_number: int | None = None
    paragraph_number: int | None = None


@dataclass(frozen=True, slots=True)
class ParsedDocument:
    """Ordered document blocks used by downstream clause analysis."""

    blocks: tuple[TextBlock, ...]
    full_text: str
