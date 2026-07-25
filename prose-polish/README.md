# prose-polish

A lightweight, **Markdown-aware** Python client into [LanguageTool](https://languagetool.org)
for polishing generated documents — e.g. the output of a research pipeline —
without dragging in the full heavyweight Java distribution (no Swing GUI, no 40
bundled languages, no fat-jar).

> The grammar **engine** is, and always will be, LanguageTool (Java). There is no
> equivalent pure-Python reimplementation. What this package does is keep *your*
> side thin: a clean Python interface that talks to LanguageTool however you run
> it, and that understands Markdown so it doesn't grammar-check your code blocks.

## Why this shape

We deliberately start with the **off-the-shelf** path to prove the value before
building anything custom:

1. **Public API** (default) — zero infra, zero download. Hits LanguageTool's
   hosted `/v2/check`. _Rate-limited, and your text goes to a third party._
2. **Managed local server** (`--local`) — `language_tool_python` downloads and
   runs LanguageTool locally for you. Private, no rate limit; large first-run
   download.
3. **Your own server** (`--server URL`) — point at a LanguageTool server you
   run. The endgame: a trimmed **core + English** assembly built from this fork
   on the `hack` branch, run as a warm sidecar. (Not built yet — this is the
   planned upgrade once the value is proven.)

## Install

```sh
cd prose-polish
pip install -e .            # installs language_tool_python too
```

## Use it as a library

```python
from prose_polish import polish_document, public_api_backend

text = open("report.md").read()
with public_api_backend("en-US") as backend:
    result = polish_document(text, backend, apply_safe_fixes=True)

for issue in result.issues:
    tag = "AUTO" if issue.safe else "review"
    print(f"[{tag}] {issue.rule_id}: {issue.message} -> {issue.suggestions[:1]}")

print(result.corrected_text)   # safe fixes applied; None if apply_safe_fixes=False
```

## Use it from the shell

```sh
prose-polish report.md                 # check via public API, print findings
prose-polish report.md --fix           # also write safe fixes back to the file
prose-polish report.md --fix -o out.md # write the corrected copy elsewhere
prose-polish report.md --json          # machine-readable findings (for a pipeline)
prose-polish report.md --local         # use a managed local LT server
prose-polish report.md --server http://localhost:8081
cat report.md | prose-polish           # read from stdin
```

## What "safe to auto-apply" means

A finding is auto-applied only when **all** hold:

- it has **exactly one** suggested replacement (unambiguous), and
- its issue type is in the safe set — by default `misspelling` and
  `typographical` (spelling + punctuation/spacing), and
- its text span maps back to a contiguous run of the original document (so the
  splice is exact).

Everything else — grammar, style, multi-suggestion findings — is **reported for
review** but never silently rewritten. Pass a different `safe_issue_types` set
to `polish_document` to widen this (e.g. include `grammar`).

## Markdown handling

Before checking, fenced code blocks (```` ``` ````/`~~~`) and single-line inline
code spans (`` `like_this` ``) are stripped so the checker never flags code,
while an offset map is kept so reported issues and applied fixes line up with the
original document. Runs of horizontal whitespace are collapsed (newlines kept).

_Known v1 limit:_ inline code is matched as single-backtick, single-line spans.

## Tests

Offline — they use a fake backend, so no network and no LanguageTool download:

```sh
python3 tests/test_markdown_mask.py
python3 tests/test_polish.py
# or, with pytest installed:
pytest
```
