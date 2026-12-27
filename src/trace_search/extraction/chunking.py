from __future__ import annotations

import re
from dataclasses import dataclass

from trace_search.config import get_settings
from trace_search.extraction.fences import headings_outside_fences

_SECTION_HEADING = re.compile(r"^#{1,3}\s", re.MULTILINE)
_BREADCRUMB_HEADING = re.compile(r"^[ \t]*#{1,6}[ \t]+(\S.*)$", re.MULTILINE)


@dataclass(frozen=True)
class ChunkingParams:
    """Resolved chunk sizing and overlap behavior (character-based)."""

    max_size: int
    overlap_size: int

    def size(self, text: str) -> int:
        return len(text)

    def overlap(self, chunk: str) -> str:
        if self.overlap_size <= 0:
            return ""
        return chunk[-self.overlap_size :] if len(chunk) > self.overlap_size else chunk


def _split_oversized_text(text: str, *, params: ChunkingParams) -> list[str]:
    """Split one oversized text block into windows without losing content."""
    if params.size(text) <= params.max_size:
        return [text]

    overlap = params.overlap_size if 0 < params.overlap_size < params.max_size else 0
    # Stop before a window that would only repeat the previous window's overlap.
    starts = range(0, len(text) - overlap, params.max_size - overlap)
    return [text[start : start + params.max_size] for start in starts]


def _prepend_overlap_if_fits(
    overlap: str,
    chunk: str,
    *,
    params: ChunkingParams,
) -> str:
    """Prefix overlap only when it does not force truncating the new chunk."""
    if not overlap:
        return chunk
    combined = f"{overlap}\n\n{chunk}"
    if params.size(combined) <= params.max_size:
        return combined
    return chunk


def _merge_tiny_chunks(chunks: list[str], *, params: ChunkingParams) -> list[str]:
    """Merge tiny chunks into neighbors to preserve context and reduce fragmentation."""
    if len(chunks) <= 1:
        return chunks

    tiny_threshold = 200 if params.max_size >= 200 else max(10, int(params.max_size * 0.5))

    merged: list[str] = []
    i = 0
    while i < len(chunks):
        chunk = chunks[i]
        if params.size(chunk) >= tiny_threshold:
            merged.append(chunk)
            i += 1
            continue

        # Prefer merging with next chunk to keep heading context with its section.
        if i + 1 < len(chunks):
            combined_next = f"{chunk}\n\n{chunks[i + 1]}"
            if params.size(combined_next) <= params.max_size:
                merged.append(combined_next)
                i += 2
                continue

        # Fall back to previous chunk if it fits.
        if merged:
            combined_prev = f"{merged[-1]}\n\n{chunk}"
            if params.size(combined_prev) <= params.max_size:
                merged[-1] = combined_prev
                i += 1
                continue

        merged.append(chunk)
        i += 1

    return merged


def _extract_heading_context(section: str) -> str:
    """Extract contiguous markdown headings from the start of a section."""
    lines = []
    for line in section.splitlines():
        if line.strip().startswith("#"):
            lines.append(line.strip())
            continue
        if line.strip() == "":
            continue
        break
    return "\n".join(lines).strip()


def _prefix_heading_context(
    chunks: list[str],
    context: str,
    *,
    params: ChunkingParams,
) -> list[str]:
    """Prefix heading context to chunks where it fits, to preserve section meaning."""
    if not context or len(chunks) <= 1:
        return chunks

    prefixed: list[str] = [chunks[0]]
    for chunk in chunks[1:]:
        if chunk.lstrip().startswith(context):
            prefixed.append(chunk)
            continue
        combined = f"{context}\n\n{chunk}"
        if params.size(combined) <= params.max_size:
            prefixed.append(combined)
        else:
            prefixed.append(chunk)
    return prefixed


def _get_heading_level(section: str) -> int | None:
    """Return heading level from the first heading line in a section, if any."""
    for line in section.splitlines():
        stripped = line.lstrip()
        if not stripped:
            continue
        if stripped.startswith("#"):
            match = re.match(r"^(#{1,6})\s", stripped)
            if match:
                return len(match.group(1))
        break
    return None


def _heading_level_changed(current_level: int | None, next_level: int | None) -> bool:
    """Decide whether to split chunks when heading levels change."""
    if current_level is None and next_level is None:
        return False
    if current_level is None or next_level is None:
        return True
    return current_level != next_level


def _resolve_chunking_params(
    max_chunk_chars: int | None,
    overlap_chars: int | None,
) -> ChunkingParams:
    """Resolve chunking parameters with defaults from settings (overlap 0 = off)."""
    return ChunkingParams(
        max_size=get_settings().char_chunk_size if max_chunk_chars is None else max_chunk_chars,
        overlap_size=get_settings().char_overlap_size if overlap_chars is None else overlap_chars,
    )


def chunk_by_headings(
    content: str,
    max_chunk_chars: int | None = None,
    *,
    overlap_chars: int | None = None,
) -> list[str]:
    """Split content by markdown headings, respecting size limits.

    Args:
        content: Markdown content to chunk.
        max_chunk_chars: Max characters per chunk.
        overlap_chars: Character overlap between chunks; 0 disables overlap.

    Returns:
        List of content chunks.
    """
    params = _resolve_chunking_params(max_chunk_chars, overlap_chars)

    # Split on headings (keep the heading with content)
    starts = [match.start() for match in headings_outside_fences(_SECTION_HEADING, content)]
    sections = [
        content[start:end] for start, end in zip([0, *starts], [*starts, len(content)], strict=True)
    ]
    sections = [s.strip() for s in sections if s.strip()]

    chunks: list[str] = []
    current_chunk = ""
    pending_overlap = ""  # overlap from previous chunk
    current_level: int | None = None

    for section in sections:
        section_level = _get_heading_level(section)
        section_size = params.size(section)
        current_size = params.size(current_chunk)

        if current_chunk and _heading_level_changed(current_level, section_level):
            chunks.append(current_chunk)
            current_chunk = ""
            current_level = None
            pending_overlap = ""
            current_size = 0

        if current_size + section_size <= params.max_size:
            current_chunk += "\n\n" + section if current_chunk else section
            if current_chunk == section:
                current_level = section_level
        else:
            if current_chunk:
                chunks.append(current_chunk)
                pending_overlap = params.overlap(current_chunk)
                current_level = None

            # If section itself is too large, split it further
            if section_size > params.max_size:
                sub_chunks = chunk_by_paragraphs(
                    section,
                    max_chunk_chars=max_chunk_chars,
                    overlap_chars=overlap_chars,
                )
                heading_context = _extract_heading_context(section)
                sub_chunks = _prefix_heading_context(
                    sub_chunks,
                    heading_context,
                    params=params,
                )
                if pending_overlap and sub_chunks:
                    sub_chunks[0] = _prepend_overlap_if_fits(
                        pending_overlap,
                        sub_chunks[0],
                        params=params,
                    )
                chunks.extend(sub_chunks)
                if sub_chunks:
                    pending_overlap = params.overlap(sub_chunks[-1])
                current_chunk = ""
                current_level = None
            else:
                current_chunk = _prepend_overlap_if_fits(
                    pending_overlap,
                    section,
                    params=params,
                )
                pending_overlap = ""
                current_level = section_level

    if current_chunk:
        chunks.append(current_chunk)

    if not chunks:
        return [content]

    return _merge_tiny_chunks(chunks, params=params)


def chunk_by_paragraphs(
    content: str,
    max_chunk_chars: int | None = None,
    *,
    overlap_chars: int | None = None,
) -> list[str]:
    """Split content by paragraphs for large sections.

    Args:
        content: Content to chunk.
        max_chunk_chars: Max characters per chunk.
        overlap_chars: Character overlap between chunks; 0 disables overlap.

    Returns:
        List of content chunks.
    """
    params = _resolve_chunking_params(max_chunk_chars, overlap_chars)

    paragraphs = content.split("\n\n")
    chunks: list[str] = []
    current_chunk = ""
    pending_overlap = ""

    for para in paragraphs:
        if not para:
            continue
        para_size = params.size(para)

        if para_size > params.max_size:
            if current_chunk:
                chunks.append(current_chunk)
                pending_overlap = params.overlap(current_chunk)
                current_chunk = ""

            sub_chunks = _split_oversized_text(para, params=params)
            if pending_overlap and sub_chunks:
                sub_chunks[0] = _prepend_overlap_if_fits(
                    pending_overlap,
                    sub_chunks[0],
                    params=params,
                )
                pending_overlap = ""
            chunks.extend(sub_chunks)
            if sub_chunks:
                pending_overlap = params.overlap(sub_chunks[-1])
            continue

        if current_chunk:
            candidate = f"{current_chunk}\n\n{para}"
        else:
            candidate = _prepend_overlap_if_fits(
                pending_overlap,
                para,
                params=params,
            )

        if params.size(candidate) <= params.max_size:
            current_chunk = candidate
            if pending_overlap:
                pending_overlap = ""
        else:
            if current_chunk:
                chunks.append(current_chunk)
                pending_overlap = params.overlap(current_chunk)

            # Start new chunk with overlap if applicable
            current_chunk = _prepend_overlap_if_fits(
                pending_overlap,
                para,
                params=params,
            )
            pending_overlap = ""

    if current_chunk:
        chunks.append(current_chunk)

    return chunks


def create_contextual_chunk(title: str, folder: str, chunk: str, lead: str = "") -> str:
    """Add document context to chunk (Anthropic's contextual retrieval pattern).

    ``lead`` carries the document card (aliases, summary) on the first chunk.
    """
    body = f"{lead}\n{chunk}" if lead else chunk
    return f"Document: {title}\nFolder: {folder}\n\n{body}".rstrip()


def extract_breadcrumb(chunk: str, title: str) -> str:
    """Extract a readable heading breadcrumb from a chunk."""
    headings = [
        match.group(1).strip() for match in headings_outside_fences(_BREADCRUMB_HEADING, chunk)
    ]
    if headings:
        return " > ".join(headings[-3:])
    return title
