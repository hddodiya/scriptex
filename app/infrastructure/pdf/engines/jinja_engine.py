"""infrastructure/pdf/engines/jinja_engine.py — Jinja LaTeX rendering engine.

Renders template.tex.j2, using pypandoc internally to handle targeted
Markdown-to-LaTeX conversions and raw LaTeX sanitization.
"""

from __future__ import annotations

import html as _html
import json
import os
import re
from typing import Any

import pypandoc
from jinja2 import Environment, FileSystemLoader

from app.core import escape_latex, sanitize_latex_raw, unicode_to_latex
from app.core.logging_config import get_logger

logger = get_logger(__name__)


class JinjaEngine:
    """Jinja2 rendering engine configured for LaTeX output."""

    def __init__(self, template_dir: str) -> None:
        """Initialize the Jinja environment with LaTeX-safe delimiters.

        Args:
            template_dir: Absolute path to directory containing .tex.j2 templates.

        Raises:
            ValueError: If *template_dir* does not exist.
        """
        if not template_dir or not os.path.exists(template_dir):
            raise ValueError(
                f"JinjaEngine failed: Template directory not found at {template_dir}"
            )

        self._verify_pandoc()

        self.env = Environment(
            loader=FileSystemLoader(template_dir),
            block_start_string='<%',
            block_end_string='%>',
            variable_start_string='<<',
            variable_end_string='>>',
            comment_start_string='<#',
            comment_end_string='#>',
            autoescape=False,  # LaTeX requires manual/specific escaping
        )

        self._register_filters()
        self._register_globals()

    # ── Setup helpers ────────────────────────────────────────────

    @staticmethod
    def _verify_pandoc() -> None:
        """Raise RuntimeError if Pandoc is not available."""
        try:
            pypandoc.get_pandoc_version()
        except Exception as exc:
            raise RuntimeError(
                "Pandoc is not installed or not found on PATH — "
                "PDF generation requires Pandoc. "
                f"Install it from https://pandoc.org/installing.html ({exc})"
            ) from exc

    def _register_filters(self) -> None:
        """Attach custom Jinja filters used in template.tex.j2."""
        self.env.filters["markdown2latex"] = self._markdown_to_latex
        # escape_latex MUST run before unicode_to_latex so the LaTeX commands
        # added by unicode_to_latex (e.g. $\sum$, \textsuperscript{2}) are not
        # re-escaped into literal text by the backslash/dollar/brace escapes.
        self.env.filters["esc"] = lambda x: unicode_to_latex(escape_latex(str(x))) if x else ''
        self.env.filters["normalize_path"] = self._normalize_path
        self.env.filters["raw"] = self._clean_raw_latex
        self.env.filters["raw_cell"] = self._clean_raw_latex_cell
        self.env.filters["sanitize_latex"] = lambda x: sanitize_latex_raw(
            self._clean_raw_latex(x)
        )

    def _register_globals(self) -> None:
        """Attach global helper functions used in template.tex.j2."""
        self.env.globals["json_loads"] = self._safe_json_loads
        self.env.globals["is_empty_markdown"] = self._is_empty_markdown
        self.env.globals["safe_row"] = self._safe_row

    # ── Filters ──────────────────────────────────────────────────

    def _markdown_to_latex(self, md_content: Any) -> str:
        """Convert an EasyMDE Markdown string to LaTeX via Pandoc.

        Args:
            md_content: Raw Markdown text (may contain residual HTML).

        Returns:
            LaTeX string, or a bold error marker on failure.
        """
        if self._is_empty_markdown(md_content):
            return ""
        try:
            content = str(md_content)

            # Backward compat: strip residual Quill HTML from records created
            # before the EasyMDE migration (e.g. <p>, <strong>, &amp;).
            if re.search(r"<[a-zA-Z/]", content):
                # Preserve paragraph/list structure: convert block-closing tags
                # to newlines BEFORE stripping, so items end up on separate
                # lines and Pandoc can recognise numbered/bulleted lists.
                content = re.sub(r'<br\s*/?>', '\n', content, flags=re.IGNORECASE)
                content = re.sub(
                    r'</(?:p|li|h[1-6]|div|tr|td|th)[^>]*>',
                    '\n', content, flags=re.IGNORECASE
                )
                content = re.sub(r"<[^>]+>", "", content)
                content = _html.unescape(content)
            content = content.strip()
            if not content:
                return ""

            # Pandoc Markdown requires a blank line before a list when it
            # immediately follows a non-blank line (paragraph).  Without it,
            # "1. Item" lines are treated as paragraph text and rendered
            # inline.  Insert the required blank line automatically.
            content = re.sub(r'(?m)(?<=\S)\n(?=\d+\.\s)', '\n\n', content)
            content = re.sub(r'(?m)(?<=\S)\n(?=[*\-+]\s)', '\n\n', content)

            # Replace Unicode chars that pdflatex cannot handle before Pandoc
            # sees them (e.g. superscript/subscript digits, Greek letters, ∑).
            content = unicode_to_latex(content)

            # +raw_tex lets inline LaTeX (\ce{}, $math$, \xrightarrow{})
            # pass through unchanged.  All table extensions are disabled
            # because \begin{longtable} is forbidden inside paracol.
            latex_out = pypandoc.convert_text(
                content,
                "latex",
                format=(
                    "markdown+raw_tex"
                    "-pipe_tables-grid_tables-multiline_tables-simple_tables"
                ),
                extra_args=["--wrap=none"],
            )
            return latex_out.strip()
        except Exception as exc:
            logger.error(
                "Pandoc conversion failed",
                extra={
                    "input_preview": str(md_content)[:200],
                    "error": str(exc),
                },
            )
            return "\\textbf{[Format Error]}"

    def _clean_raw_latex(self, text: Any) -> str:
        """Filter for ``|raw`` and ``|sanitize_latex``.

        Delegates to :meth:`_markdown_to_latex` so Markdown formatting
        (bold, bullets, italic) works even when the LaTeX toggle is on,
        while raw LaTeX commands pass through via the ``+raw_tex`` extension.
        """
        return self._markdown_to_latex(text)

    def _clean_raw_latex_cell(self, text: Any) -> str:
        """Filter for ``|raw_cell`` — table-cell-safe variant of ``|raw``.

        Converts Pandoc-generated ``itemize`` / ``enumerate`` environments
        into inline equivalents (``\\textbullet`` items separated by
        ``\\newline``) so that they do not break ``supertabular`` cells
        whose column spec uses ``\\centering``.
        """
        latex = self._markdown_to_latex(text)
        return self._make_table_cell_safe(latex)

    @staticmethod
    def _normalize_path(path: Any) -> str:
        """Ensure paths use forward slashes for LaTeX cross-platform compat."""
        if not path:
            return ""
        return str(path).replace("\\", "/")

    # ── Global helpers ───────────────────────────────────────────

    @staticmethod
    def _safe_json_loads(json_str: str | None) -> Any:
        """Parse a JSON string, raising on corruption.

        Args:
            json_str: Raw JSON text.

        Returns:
            Parsed Python object (list or dict).

        Raises:
            ValueError: If *json_str* cannot be decoded.
        """
        if not json_str:
            return []
        try:
            return json.loads(json_str)
        except (json.JSONDecodeError, TypeError) as exc:
            logger.error(
                "Invalid JSON in journal data — aborting PDF render",
                extra={"input_preview": str(json_str)[:200], "error": str(exc)},
            )
            raise ValueError(f"Corrupt journal data (invalid JSON): {exc}") from exc

    @staticmethod
    def _is_empty_markdown(md_str: Any) -> bool:
        """Return ``True`` if a Markdown string is effectively empty."""
        return len(str(md_str).strip()) == 0 if md_str else True

    @staticmethod
    def _make_table_cell_safe(latex: str) -> str:
        """Convert ``itemize`` / ``enumerate`` environments to inline form.

        ``\\begin{itemize}`` and ``\\begin{enumerate}`` create
        paragraph-level structures that are illegal inside
        ``supertabular`` cells with ``\\centering\\arraybackslash``
        column specs.  This helper flattens them into compact inline
        representations using ``\\textbullet`` (for bullets) and
        ``1.`` / ``2.`` prefixes (for numbered lists), separated by
        ``\\newline`` so items still appear on separate lines within
        the cell.
        """
        if not latex:
            return latex

        def _flatten_list(match: re.Match) -> str:
            """Replace a single itemize/enumerate block."""
            env_name = match.group(1)  # 'itemize' or 'enumerate'
            body = match.group(2)
            # Split on \item, ignoring the empty string before the first one
            items = re.split(r'\\item\b\s*', body)
            items = [item.strip() for item in items if item.strip()]
            parts = []
            for idx, item in enumerate(items, 1):
                if env_name == 'enumerate':
                    parts.append(f'{idx}. {item}')
                else:
                    parts.append(f'\\textbullet~{item}')
            return ' \\newline\n'.join(parts)

        # Handle both itemize and enumerate, including nested optional args
        # like \begin{itemize}[...].  Use re.DOTALL so '.' matches newlines.
        latex = re.sub(
            r'\\begin\{(itemize|enumerate)\}(?:\[[^\]]*\])?\s*(.*?)\s*\\end\{\1\}',
            _flatten_list,
            latex,
            flags=re.DOTALL,
        )
        return latex

    @staticmethod
    def _safe_row(row: Any, ncols: int) -> list[str]:
        """Pad or truncate *row* so it has exactly *ncols* elements."""
        if not isinstance(row, list):
            return [""] * ncols
        if len(row) >= ncols:
            return row[:ncols]
        return row + [""] * (ncols - len(row))

    # ── Public API ───────────────────────────────────────────────

    def render(self, template_name: str, context: dict[str, Any]) -> str:
        """Render the named template with *context* variables."""
        template = self.env.get_template(template_name)
        return template.render(**context)