"""Check a Markdown document for grammar/style issues and optionally apply the
safe fixes, mapping everything back to the original document's offsets."""

from __future__ import annotations

from dataclasses import dataclass

from .backend import Backend, RawMatch
from .markdown_mask import map_span, mask_markdown

# Issue types we consider safe enough to auto-apply *when there is exactly one
# suggestion*. Spelling and typography fixes are unambiguous; grammar/style are
# left to human review by default (toggle via ``safe_issue_types``).
DEFAULT_SAFE_ISSUE_TYPES = frozenset({"misspelling", "typographical"})


@dataclass
class Issue:
    """A finding mapped onto the original document."""

    rule_id: str
    message: str
    category: str
    issue_type: str
    suggestions: list[str]
    offset: int  # offset into the ORIGINAL document
    length: int
    context: str
    safe: bool  # eligible for auto-apply (single suggestion, safe type, exact map)


@dataclass
class PolishResult:
    original_text: str
    issues: list[Issue]
    corrected_text: str | None  # None unless apply_safe_fixes=True
    applied: list[Issue]

    @property
    def safe_count(self) -> int:
        return sum(1 for i in self.issues if i.safe)


def _is_safe_type(issue_type: str, safe_types: frozenset[str]) -> bool:
    return issue_type in safe_types


def polish_document(
    text: str,
    backend: Backend,
    *,
    apply_safe_fixes: bool = False,
    safe_issue_types: frozenset[str] = DEFAULT_SAFE_ISSUE_TYPES,
) -> PolishResult:
    """Grammar-check ``text`` (treated as Markdown) via ``backend``.

    Returns a :class:`PolishResult`. When ``apply_safe_fixes`` is True, a
    corrected copy of the document is produced by splicing in the single
    suggestion of every *safe* issue (later offsets first, skipping overlaps).
    """
    clean, index_map = mask_markdown(text)
    raw_matches: list[RawMatch] = backend.check(clean)

    issues: list[Issue] = []
    for m in raw_matches:
        orig_offset, orig_length, contiguous = map_span(index_map, m.offset, m.length)
        safe = (
            contiguous
            and len(m.replacements) == 1
            and _is_safe_type(m.issue_type, safe_issue_types)
        )
        issues.append(
            Issue(
                rule_id=m.rule_id,
                message=m.message,
                category=m.category,
                issue_type=m.issue_type,
                suggestions=list(m.replacements),
                offset=orig_offset,
                length=orig_length,
                context=m.context,
                safe=safe,
            )
        )

    corrected_text: str | None = None
    applied: list[Issue] = []
    if apply_safe_fixes:
        corrected_text, applied = apply_fixes(text, issues)

    return PolishResult(
        original_text=text,
        issues=issues,
        corrected_text=corrected_text,
        applied=applied,
    )


def apply_fixes(text: str, issues: list[Issue]) -> tuple[str, list[Issue]]:
    """Splice the single suggestion of every safe issue into ``text``.

    On overlap, the earlier issue (document order) wins. Selection is done
    front-to-back; the actual splices are then applied back-to-front so earlier
    offsets stay valid. Returns the corrected text and the issues applied.
    """
    candidates = [
        i
        for i in issues
        if i.safe and i.suggestions and 0 <= i.offset and i.offset + i.length <= len(text)
    ]
    candidates.sort(key=lambda i: i.offset)

    selected: list[Issue] = []
    last_end = -1
    for issue in candidates:
        if issue.offset < last_end:  # overlaps an already-selected (earlier) fix
            continue
        selected.append(issue)
        last_end = issue.offset + issue.length

    result = text
    for issue in reversed(selected):  # splice back-to-front
        start, end = issue.offset, issue.offset + issue.length
        result = result[:start] + issue.suggestions[0] + result[end:]

    return result, selected
