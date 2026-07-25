"""Offline tests for the Markdown masking + offset mapping. No network/JVM."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from prose_polish.markdown_mask import map_span, mask_markdown  # noqa: E402


def test_plain_prose_is_unchanged_and_maps_identically():
    text = "The cat sat on the mat."
    clean, index_map = mask_markdown(text)
    assert clean == text
    assert index_map == list(range(len(text)))


def test_fenced_code_block_is_removed():
    text = "Intro text.\n\n```python\nx = teh_bug\n```\n\nOutro text."
    clean, _ = mask_markdown(text)
    assert "teh_bug" not in clean
    assert "Intro text." in clean
    assert "Outro text." in clean


def test_inline_code_removed_without_joining_words():
    text = "Call the `frobnicate` helper now."
    clean, index_map = mask_markdown(text)
    assert "frobnicate" not in clean and "frobnicate".replace("o", "o") not in clean
    assert "`" not in clean
    # words must not be glued together
    assert "Call the helper now." == clean
    # offset map stays consistent with clean length
    assert len(index_map) == len(clean)


def test_inline_code_with_no_surrounding_spaces_gets_separator():
    text = "x=`a`+`b` done"
    clean, _ = mask_markdown(text)
    # each removed span replaced by a single space -> no glued tokens
    assert "``" not in clean
    assert "  " not in clean  # horizontal whitespace collapsed


def test_map_span_back_to_original_after_inline_removal():
    text = "Use `cfg` to teh end."
    clean, index_map = mask_markdown(text)
    # locate the typo "teh" in the clean text
    off = clean.index("teh")
    orig_off, orig_len, contiguous = map_span(index_map, off, 3)
    assert contiguous
    assert text[orig_off : orig_off + orig_len] == "teh"


def test_map_span_non_contiguous_flagged():
    text = "a `x` b"
    clean, index_map = mask_markdown(text)
    # "a b" in clean; a span covering the introduced separator straddles the
    # dropped region and must be reported non-contiguous.
    orig_off, orig_len, contiguous = map_span(index_map, 0, len(clean))
    assert contiguous is False


def _run():
    fns = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for fn in fns:
        fn()
        print(f"ok  {fn.__name__}")
    print(f"\n{len(fns)} passed")


if __name__ == "__main__":
    _run()
