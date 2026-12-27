import pytest

from trace_search.config import settings
from trace_search.extraction.chunking import (
    chunk_by_headings,
    chunk_by_paragraphs,
    extract_breadcrumb,
)
from trace_search.extraction.fences import fenced_spans

SAMPLE_MARKDOWN = """# Document Title

This is the introduction paragraph with some text.

## Section One

This is the first section with important content.

### Subsection 1.1

Detailed content in the subsection.

## Section Two

Second section with more content that spans multiple sentences.
This adds more length to test size limits.

### Subsection 2.1

More detailed content here.

## Section Three

Final section with concluding remarks.
"""

LONG_PARAGRAPH = "This is a very long paragraph. " * 100  # ~3200 chars

LARGE_SECTION = f"""# Large Section

{LONG_PARAGRAPH}

Another paragraph here.

{LONG_PARAGRAPH}

And yet another paragraph.
"""


class TestChunkByHeadings:
    def test_basic_chunking(self):
        chunks = chunk_by_headings(SAMPLE_MARKDOWN, overlap_chars=0)
        assert len(chunks) > 0
        assert all(chunk.strip() for chunk in chunks)

    def test_respects_max_chars(self):
        max_chars = 500
        chunks = chunk_by_headings(
            SAMPLE_MARKDOWN,
            max_chunk_chars=max_chars,
            overlap_chars=0,
        )
        for chunk in chunks:
            assert len(chunk) <= max_chars, f"Chunk exceeds {max_chars} chars: {len(chunk)}"

    def test_preserves_content(self):
        chunks = chunk_by_headings(SAMPLE_MARKDOWN, overlap_chars=0)
        combined = "\n".join(chunks)
        assert "Document Title" in combined
        assert "Section One" in combined
        assert "Section Two" in combined

    def test_large_section_splits(self):
        chunks = chunk_by_headings(
            LARGE_SECTION,
            max_chunk_chars=1000,
            overlap_chars=0,
        )
        assert len(chunks) > 1

    def test_empty_content(self):
        chunks = chunk_by_headings("", overlap_chars=0)
        assert len(chunks) == 1


class TestChunkByHeadingsWithOverlap:
    def test_overlap_enabled(self):
        """Forces size-based splits within one heading to verify overlap is applied."""
        overlap_chars = 50
        content = "# Big Section\n\n" + "\n\n".join(
            f"Paragraph {i} with enough text to take up space in the chunk." for i in range(20)
        )
        chunks = chunk_by_headings(
            content,
            max_chunk_chars=300,
            overlap_chars=overlap_chars,
        )
        assert len(chunks) > 1
        found_overlap = False
        for i in range(1, len(chunks)):
            prev_tail = chunks[i - 1][-overlap_chars:]
            if any(word in chunks[i] for word in prev_tail.split() if len(word) > 3):
                found_overlap = True
                break
        assert found_overlap, "No overlap content found between any consecutive chunks"

    def test_more_chunks_with_overlap(self):
        without_overlap = chunk_by_headings(
            SAMPLE_MARKDOWN,
            max_chunk_chars=300,
            overlap_chars=0,
        )
        with_overlap = chunk_by_headings(
            SAMPLE_MARKDOWN,
            max_chunk_chars=300,
            overlap_chars=50,
        )
        assert len(with_overlap) >= len(without_overlap)


class TestChunkByParagraphs:
    def test_basic_chunking(self):
        content = "Para 1.\n\nPara 2.\n\nPara 3."
        chunks = chunk_by_paragraphs(content, overlap_chars=0)
        assert len(chunks) > 0

    def test_respects_max_chars(self):
        max_chars = 100
        chunks = chunk_by_paragraphs(
            LONG_PARAGRAPH,
            max_chunk_chars=max_chars,
            overlap_chars=0,
        )
        for chunk in chunks:
            assert len(chunk) <= max_chars

    def test_oversized_paragraph_preserves_all_content(self):
        """A single oversized paragraph is split, not truncated."""
        content = "".join(f"{i:03d}" for i in range(120))
        chunks = chunk_by_paragraphs(
            content,
            max_chunk_chars=100,
            overlap_chars=0,
        )
        assert len(chunks) > 1
        assert all(len(chunk) <= 100 for chunk in chunks)
        assert "".join(chunks) == content

    def test_single_paragraph_fits(self):
        content = "This is a short paragraph."
        chunks = chunk_by_paragraphs(
            content,
            max_chunk_chars=1000,
            overlap_chars=0,
        )
        assert len(chunks) == 1
        assert chunks[0] == content


class TestChunkByParagraphsWithOverlap:
    def test_overlap(self):
        content = "A" * 200 + "\n\n" + "B" * 200 + "\n\n" + "C" * 200
        chunks = chunk_by_paragraphs(
            content,
            max_chunk_chars=250,
            overlap_chars=30,
        )
        assert len(chunks) >= 2


class TestDefaultConfiguration:
    def test_defaults_loaded(self):
        assert settings.char_chunk_size == 1500
        assert settings.char_overlap_size == 100

    def test_chunk_by_headings_uses_defaults(self):
        chunks = chunk_by_headings(SAMPLE_MARKDOWN)
        assert len(chunks) > 0

    def test_chunk_by_paragraphs_uses_defaults(self):
        chunks = chunk_by_paragraphs("Para 1.\n\nPara 2.")
        assert len(chunks) > 0


class TestEdgeCases:
    def test_only_whitespace(self):
        chunks = chunk_by_headings("   \n\n   ", overlap_chars=0)
        assert len(chunks) == 1

    def test_single_heading_no_content(self):
        chunks = chunk_by_headings("# Title", overlap_chars=0)
        assert len(chunks) == 1
        assert "Title" in chunks[0]

    def test_no_headings(self):
        content = "Just plain text.\n\nAnother paragraph.\n\nThird one."
        chunks = chunk_by_headings(content, overlap_chars=0)
        assert len(chunks) >= 1

    def test_unicode_content(self):
        content = "# Titel\n\nHej varlden! This has some Swedish characters."
        chunks = chunk_by_headings(content, overlap_chars=0)
        assert len(chunks) > 0
        assert "varlden" in chunks[0]

    def test_very_small_chunk_size(self):
        chunks = chunk_by_headings(
            SAMPLE_MARKDOWN,
            max_chunk_chars=50,
            overlap_chars=0,
        )
        assert len(chunks) > 0

    def test_large_plain_text_keeps_tail_content(self):
        """Heading chunking should not drop the tail of a long plain-text block."""
        content = "A" * 250 + "TAIL"
        chunks = chunk_by_headings(
            content,
            max_chunk_chars=100,
            overlap_chars=0,
        )
        assert "TAIL" in "".join(chunks)

    def test_heading_overlap_never_truncates_next_section_tail(self):
        content = "# A\n\n" + "a" * 80 + "\n\n# B\n\n" + "B" * 70 + "TAIL"
        chunks = chunk_by_headings(
            content,
            max_chunk_chars=100,
            overlap_chars=30,
        )
        assert "TAIL" in "".join(chunks)


class TestDefaultChunkingParameters:
    def test_heading_chunking_uses_default_limits(self):
        chunks = chunk_by_headings(SAMPLE_MARKDOWN, max_chunk_chars=1000)
        assert len(chunks) > 0

    def test_paragraph_chunking_uses_default_limits(self):
        chunks = chunk_by_paragraphs("Para 1.\n\nPara 2.", max_chunk_chars=500)
        assert len(chunks) > 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])


@pytest.mark.parametrize("fence", ["```", "~~~", "````"])
def test_comments_in_fenced_code_do_not_split_or_name_a_section(fence):
    setup = f"# Setup\n\n{'step ' * 40}\n\n{fence}bash\n# install\nuv sync\n{fence}"
    content = f"{setup}\n\n## Use\n\n" + "word " * 40
    chunks = chunk_by_headings(content, 300, overlap_chars=0)
    assert chunks[0] == setup
    assert extract_breadcrumb(chunks[0], "Doc") == "Setup"
    assert extract_breadcrumb(chunks[1], "Doc") == "Use"


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        ("```\n# a\n```\n# b", ["```\n# a\n```"]),
        ("tail\n```\n# b\n```sh\n# c\n```\n", ["```sh\n# c\n```"]),
        ("````md\n```sh\n# a\n```\n````\n", ["````md\n```sh\n# a\n```\n````"]),
        ("```sh\n# cut off", []),
    ],
)
def test_fenced_spans_cover_only_closed_fences(content, expected):
    assert [content[start:end] for start, end in fenced_spans(content)] == expected


def test_split_text_does_not_end_with_a_window_of_repeated_overlap():
    text = "".join(chr(0x4E00 + i) for i in range(190))
    chunks = chunk_by_paragraphs(text, 100, overlap_chars=10)
    assert chunks == [text[:100], text[90:]]
