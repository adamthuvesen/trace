"""Find fenced code blocks, whose `# comment` lines are not Markdown headings."""

from __future__ import annotations

import re

_FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$", re.MULTILINE)


def fenced_spans(content: str) -> list[tuple[int, int]]:
    """Return the character span of every closed fence in ``content``.

    A chunk can start or end inside a fence, so an unpaired marker opens nothing.
    A marker with an info string cannot close a fence; it starts a new one.
    """
    spans: list[tuple[int, int]] = []
    opening: re.Match[str] | None = None
    for marker in _FENCE.finditer(content):
        if opening is not None and (
            marker[1][0] != opening[1][0] or len(marker[1]) < len(opening[1])
        ):
            continue
        if opening is None or marker[2].strip():
            opening = marker
            continue
        spans.append((opening.start(), marker.end()))
        opening = None
    return spans


def headings_outside_fences(pattern: re.Pattern[str], content: str) -> list[re.Match[str]]:
    """Return the matches of a heading pattern that are not inside fenced code."""
    spans = fenced_spans(content)
    return [
        match
        for match in pattern.finditer(content)
        if not any(start <= match.start() < end for start, end in spans)
    ]
