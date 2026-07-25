"""prose-polish — a lightweight Python interface to LanguageTool for polishing
generated Markdown documents (e.g. research-pipeline output).

The grammar engine itself is LanguageTool (Java); this package is the thin,
Markdown-aware, document-oriented client around it. Start with the hosted public
API to prove value, then point it at a local or self-hosted server later.
"""

from .backend import (
    Backend,
    RawMatch,
    managed_local_backend,
    public_api_backend,
    remote_server_backend,
)
from .markdown_mask import map_span, mask_markdown
from .polish import (
    DEFAULT_SAFE_ISSUE_TYPES,
    Issue,
    PolishResult,
    apply_fixes,
    polish_document,
)

__version__ = "0.1.0"

__all__ = [
    "Backend",
    "RawMatch",
    "public_api_backend",
    "managed_local_backend",
    "remote_server_backend",
    "mask_markdown",
    "map_span",
    "Issue",
    "PolishResult",
    "polish_document",
    "apply_fixes",
    "DEFAULT_SAFE_ISSUE_TYPES",
]
