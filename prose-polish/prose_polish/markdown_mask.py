"""Mask non-prose regions of a Markdown document before grammar-checking.

Generated research documents are Markdown: they contain fenced code blocks and
inline code spans that a grammar checker would flag as nonsense. We strip those
regions to produce a "clean" prose-only string, while recording an index map so
any character offset reported against the clean string can be translated back to
the original document — for reporting *and* for splicing corrections in place.

The clean stream also collapses runs of horizontal whitespace (spaces/tabs) to a
single space. This both removes the gaps introduced by dropping inline code and
avoids spurious "double space" findings; newlines are always preserved so that
sentence/paragraph boundaries survive.

Limitations (acceptable for v1, documented for callers):
- Inline code is matched as single-backtick, single-line spans (``` `like_this` ```).
  Multi-backtick / multi-line inline spans are rare in generated prose.
"""

from __future__ import annotations

import re

# A fenced code block: an opening fence (>=3 backticks or tildes) on its own
# line, everything up to a closing line using the same fence character.
_FENCE_RE = re.compile(r"(?ms)^[ \t]*(`{3,}|~{3,}).*?^[ \t]*\1[ \t]*$")

# An inline code span: a single-backtick run on one line.
_INLINE_RE = re.compile(r"`[^`\n]+`")


def _merge_spans(spans: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Sort and merge overlapping/adjacent (start, end) spans."""
    merged: list[tuple[int, int]] = []
    for start, end in sorted(spans):
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def mask_markdown(text: str) -> tuple[str, list[int]]:
    """Return ``(clean_text, index_map)`` for a Markdown document.

    ``clean_text`` contains only prose (code regions removed, horizontal
    whitespace collapsed). ``index_map[i]`` is the index in the original
    ``text`` of the i-th character of ``clean_text``.
    """
    fenced = [m.span() for m in _FENCE_RE.finditer(text)]

    def in_fenced(i: int) -> bool:
        return any(s <= i < e for s, e in fenced)

    skips = list(fenced)
    for m in _INLINE_RE.finditer(text):
        if not in_fenced(m.start()):
            skips.append(m.span())
    merged = _merge_spans(skips)

    clean: list[str] = []
    index_map: list[int] = []
    skip_idx = 0
    i, n = 0, len(text)

    def is_h_space(c: str) -> bool:
        return c == " " or c == "\t"

    while i < n:
        # Jump over the next skip region if we've reached it.
        if skip_idx < len(merged) and i >= merged[skip_idx][0]:
            start, end = merged[skip_idx]
            i = end
            skip_idx += 1
            # Emit a single separating space only if dropping the region would
            # otherwise join two words together.
            if clean and not clean[-1].isspace():
                if i < n and not is_h_space(text[i]) and text[i] != "\n":
                    clean.append(" ")
                    index_map.append(start)
            continue

        c = text[i]
        # Collapse runs of horizontal whitespace to a single character.
        if is_h_space(c) and clean and is_h_space(clean[-1]):
            i += 1
            continue
        clean.append(c)
        index_map.append(i)
        i += 1

    return "".join(clean), index_map


def map_span(
    index_map: list[int], clean_offset: int, clean_length: int
) -> tuple[int, int, bool]:
    """Translate a (offset, length) span in clean coordinates to the original.

    Returns ``(orig_offset, orig_length, contiguous)``. ``contiguous`` is True
    only when the clean span maps to an unbroken run of original characters
    (i.e. it does not straddle a dropped code region or a collapsed whitespace
    run). Auto-apply must require ``contiguous`` so the splice is exact;
    reporting can use the offsets regardless.
    """
    if clean_length <= 0:
        if 0 <= clean_offset < len(index_map):
            return index_map[clean_offset], 0, True
        return 0, 0, False
    start = clean_offset
    end = clean_offset + clean_length - 1
    if start < 0 or end >= len(index_map):
        return 0, 0, False
    orig_start = index_map[start]
    orig_end = index_map[end] + 1
    contiguous = (orig_end - orig_start) == clean_length
    return orig_start, orig_end - orig_start, contiguous
