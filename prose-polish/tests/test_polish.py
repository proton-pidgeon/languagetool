"""Offline tests for the polish pipeline using a fake backend. No network/JVM."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from prose_polish.backend import RawMatch  # noqa: E402
from prose_polish.markdown_mask import mask_markdown  # noqa: E402
from prose_polish.polish import apply_fixes, polish_document  # noqa: E402


class FakeBackend:
    """Returns preset matches, computing offsets against the clean text it is
    given so tests exercise the real offset mapping."""

    def __init__(self, specs):
        # specs: list of (substring, length, replacements, issue_type)
        self._specs = specs

    def check(self, text):
        out = []
        for sub, length, repls, itype in self._specs:
            off = text.index(sub)
            out.append(
                RawMatch(
                    rule_id=f"RULE_{sub.upper()}",
                    message=f"problem with {sub!r}",
                    category="TYPOS",
                    issue_type=itype,
                    replacements=list(repls),
                    offset=off,
                    length=length,
                    context=f"...{sub}...",
                )
            )
        return out


def test_misspelling_single_suggestion_is_safe():
    text = "I teh quick fox."
    backend = FakeBackend([("teh", 3, ["the"], "misspelling")])
    result = polish_document(text, backend)
    assert len(result.issues) == 1
    assert result.issues[0].safe is True
    assert result.safe_count == 1


def test_multiple_suggestions_not_safe():
    text = "It is recieve time."
    backend = FakeBackend([("recieve", 7, ["receive", "relieve"], "misspelling")])
    result = polish_document(text, backend)
    assert result.issues[0].safe is False  # ambiguous -> human review


def test_style_issue_not_safe_by_default():
    text = "This is very very good."
    backend = FakeBackend([("very very", 9, ["very"], "style")])
    result = polish_document(text, backend)
    assert result.issues[0].safe is False


def test_apply_safe_fix_splices_correctly():
    text = "I teh quick fox."
    backend = FakeBackend([("teh", 3, ["the"], "misspelling")])
    result = polish_document(text, backend, apply_safe_fixes=True)
    assert result.corrected_text == "I the quick fox."
    assert len(result.applied) == 1


def test_apply_multiple_fixes_offsets_stay_valid():
    text = "teh cat and teh dog"
    backend = FakeBackend(
        [
            ("teh cat", 3, ["the"], "misspelling"),  # first 'teh'
        ]
    )
    # craft two separate matches manually to hit both 'teh' occurrences
    clean, _ = mask_markdown(text)
    first = clean.index("teh")
    second = clean.index("teh", first + 1)

    class TwoMatches:
        def check(self, _):
            return [
                RawMatch("R1", "m", "TYPOS", "misspelling", ["the"], first, 3, ""),
                RawMatch("R2", "m", "TYPOS", "misspelling", ["the"], second, 3, ""),
            ]

    result = polish_document(text, TwoMatches(), apply_safe_fixes=True)
    assert result.corrected_text == "the cat and the dog"
    assert len(result.applied) == 2


def test_overlapping_fixes_skip_second():
    text = "abcdef"
    issues_backend = None  # build issues directly via apply_fixes
    from prose_polish.polish import Issue

    a = Issue("A", "", "", "misspelling", ["XY"], 0, 3, "", True)
    b = Issue("B", "", "", "misspelling", ["ZZ"], 2, 3, "", True)  # overlaps a
    corrected, applied = apply_fixes(text, [a, b])
    assert len(applied) == 1
    assert corrected == "XYdef"


def test_fix_inside_code_is_ignored():
    text = "Good prose. `teh code stays` here."
    backend = FakeBackend([("Good", 4, ["Good"], "misspelling")])
    result = polish_document(text, backend, apply_safe_fixes=True)
    # 'teh' inside inline code was masked out, so the checker never sees it
    clean, _ = mask_markdown(text)
    assert "teh code stays" not in clean


def _run():
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"ok  {fn.__name__}")
    print(f"\n{len(fns)} passed")


if __name__ == "__main__":
    _run()
