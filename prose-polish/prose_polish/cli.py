"""Command-line entry point: ``prose-polish [FILE] [options]``.

Examples
--------
  prose-polish report.md                 # check via the public API, print issues
  prose-polish report.md --fix           # also write safe fixes back to the file
  prose-polish report.md --fix -o out.md # write corrected copy elsewhere
  prose-polish report.md --json          # machine-readable findings
  prose-polish report.md --local         # use a managed local LT server
  prose-polish report.md --server http://localhost:8081   # your own LT server
  cat report.md | prose-polish           # read from stdin
"""

from __future__ import annotations

import argparse
import dataclasses
import json
import sys

from . import (
    backend as backends,
)
from .polish import PolishResult, polish_document


def _build_backend(args: argparse.Namespace):
    if args.server:
        return backends.remote_server_backend(args.server, language=args.language)
    if args.local:
        return backends.managed_local_backend(language=args.language)
    return backends.public_api_backend(language=args.language)


def _format_report(result: PolishResult, *, fixed: bool) -> str:
    lines: list[str] = []
    n = len(result.issues)
    if n == 0:
        return "No issues found."
    lines.append(f"{n} issue(s) found ({result.safe_count} safe to auto-apply):\n")
    for idx, issue in enumerate(result.issues, 1):
        flag = "AUTO" if issue.safe else "    "
        sug = f" -> {issue.suggestions[0]!r}" if issue.suggestions else ""
        lines.append(
            f"  [{flag}] {idx}. {issue.rule_id} ({issue.issue_type or issue.category})"
            f" @ {issue.offset}{sug}"
        )
        lines.append(f"         {issue.message}")
        if issue.context:
            lines.append(f"         …{issue.context.strip()}…")
    if fixed:
        lines.append(f"\nApplied {len(result.applied)} safe fix(es).")
    return "\n".join(lines)


def _as_json(result: PolishResult) -> str:
    payload = {
        "issue_count": len(result.issues),
        "safe_count": result.safe_count,
        "applied_count": len(result.applied),
        "issues": [dataclasses.asdict(i) for i in result.issues],
    }
    return json.dumps(payload, indent=2, ensure_ascii=False)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="prose-polish",
        description="Grammar-check a Markdown document with LanguageTool.",
    )
    parser.add_argument("file", nargs="?", help="Markdown file (defaults to stdin).")
    parser.add_argument("-l", "--language", default="en-US", help="Language code.")
    parser.add_argument(
        "--fix",
        action="store_true",
        help="Apply safe fixes (single-suggestion spelling/typography).",
    )
    parser.add_argument(
        "-o",
        "--output",
        help="Write corrected text here instead of overwriting the input file.",
    )
    parser.add_argument("--json", action="store_true", help="Emit JSON findings.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument(
        "--local", action="store_true", help="Use a managed local LT server."
    )
    group.add_argument("--server", help="URL of a LanguageTool server you run.")
    args = parser.parse_args(argv)

    if args.file:
        with open(args.file, "r", encoding="utf-8") as fh:
            text = fh.read()
    else:
        text = sys.stdin.read()

    backend = None
    try:
        backend = _build_backend(args)
        result = polish_document(text, backend, apply_safe_fixes=args.fix)
    except ImportError:
        print(
            "language_tool_python is not installed. Run: pip install language_tool_python",
            file=sys.stderr,
        )
        return 2
    except Exception as exc:  # network / rate-limit / server start failures
        print(f"Grammar backend error ({type(exc).__name__}): {exc}", file=sys.stderr)
        if not (args.local or args.server):
            print(
                "The free public API is rate-limited and shared per IP. "
                "Use --local to download and run LanguageTool privately, "
                "or --server URL for your own server.",
                file=sys.stderr,
            )
        return 3
    finally:
        if backend is not None:
            close = getattr(backend, "close", None)
            if callable(close):
                close()

    if args.json:
        print(_as_json(result))
    else:
        print(_format_report(result, fixed=args.fix), file=sys.stderr)

    if args.fix and result.corrected_text is not None:
        if args.output:
            with open(args.output, "w", encoding="utf-8") as fh:
                fh.write(result.corrected_text)
        elif args.file:
            with open(args.file, "w", encoding="utf-8") as fh:
                fh.write(result.corrected_text)
        else:
            sys.stdout.write(result.corrected_text)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
