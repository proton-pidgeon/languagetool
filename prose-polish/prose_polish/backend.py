"""Pluggable grammar-checking backends.

The rest of the package depends only on the small ``RawMatch`` shape and a
``check(text) -> list[RawMatch]`` callable, so backends are trivially swappable
and the core logic is testable without any network or JVM.

Three real backends, lightest-infra first:

- ``public_api_backend``  — LanguageTool's hosted ``/v2/check`` (no download,
  but rate-limited and sends your text to a third party).
- ``managed_local_backend`` — ``language_tool_python`` downloads and runs a
  local LanguageTool server for you (private, no rate limit; large first-run
  download).
- ``remote_server_backend`` — point at a LanguageTool server *you* run (e.g. a
  trimmed core+English assembly). The endgame for a self-hosted pipeline.

All three lazily import ``language_tool_python`` so the package imports cleanly
without it installed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Protocol


@dataclass
class RawMatch:
    """A single finding, normalized across backends. Offsets are in characters
    against the text that was passed to ``check`` (i.e. the masked clean text)."""

    rule_id: str
    message: str
    category: str
    issue_type: str
    replacements: list[str]
    offset: int
    length: int
    context: str = ""


class Backend(Protocol):
    def check(self, text: str) -> list[RawMatch]: ...


@dataclass
class _ToolBackend:
    """Wraps a ``language_tool_python`` tool, normalizing matches to RawMatch."""

    _tool: object
    _check: Callable[[str], list[RawMatch]] = field(repr=False)

    def check(self, text: str) -> list[RawMatch]:
        return self._check(text)

    def close(self) -> None:
        close = getattr(self._tool, "close", None)
        if callable(close):
            close()

    def __enter__(self) -> "_ToolBackend":
        return self

    def __exit__(self, *exc) -> None:
        self.close()


def _wrap_tool(tool: object) -> _ToolBackend:
    def check(text: str) -> list[RawMatch]:
        out: list[RawMatch] = []
        for m in tool.check(text):
            out.append(
                RawMatch(
                    rule_id=getattr(m, "ruleId", "") or "",
                    message=getattr(m, "message", "") or "",
                    category=getattr(m, "category", "") or "",
                    issue_type=getattr(m, "ruleIssueType", "") or "",
                    replacements=list(getattr(m, "replacements", []) or []),
                    offset=int(getattr(m, "offset", 0) or 0),
                    length=int(getattr(m, "errorLength", 0) or 0),
                    context=getattr(m, "context", "") or "",
                )
            )
        return out

    return _ToolBackend(_tool=tool, _check=check)


def public_api_backend(language: str = "en-US") -> _ToolBackend:
    import language_tool_python as ltp

    return _wrap_tool(ltp.LanguageToolPublicAPI(language))


def managed_local_backend(language: str = "en-US") -> _ToolBackend:
    import language_tool_python as ltp

    return _wrap_tool(ltp.LanguageTool(language))


def remote_server_backend(server_url: str, language: str = "en-US") -> _ToolBackend:
    import language_tool_python as ltp

    return _wrap_tool(ltp.LanguageTool(language, remote_server=server_url))
