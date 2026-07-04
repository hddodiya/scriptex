"""infrastructure/pdf/engines/latex_compiler.py — LaTeX to PDF compiler.

Compiles LaTeX files to PDF using pdflatex.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

from app.core.logging_config import get_logger

logger = get_logger(__name__)

# Default timeout used when no Flask app context is available.
_DEFAULT_TIMEOUT: int = 60

_AUX_EXTENSIONS: tuple[str, ...] = (
    ".aux", ".log", ".out", ".toc", ".lof", ".lot",
)


class LaTeXCompiler:
    """Compile LaTeX source files to PDF via *pdflatex*."""

    def __init__(self, output_dir: str | None = None) -> None:
        """Initialize LaTeX compiler.

        Args:
            output_dir: Directory for output files. Defaults to cwd.
        """
        self.output_dir = output_dir or os.getcwd()

        # Resolve timeout from Flask app config when available.
        try:
            from flask import current_app
            self._timeout: int = current_app.config.get(
                "PDFLATEX_TIMEOUT", _DEFAULT_TIMEOUT
            )
        except RuntimeError:
            self._timeout = _DEFAULT_TIMEOUT

    def compile(
        self,
        latex_file_path: str,
        output_filename: str | None = None,
    ) -> tuple[str | None, str | None]:
        """Compile a ``.tex`` file to PDF.

        Args:
            latex_file_path: Path to the ``.tex`` source file.
            output_filename: Optional PDF stem (without ``.pdf``).

        Returns:
            ``(pdf_path, None)`` on success, or ``(None, error_message)``
            on failure.
        """
        if not self._check_pdflatex():
            return None, (
                "pdflatex is not installed. "
                "Install with: apt install texlive-latex-base"
            )

        if not os.path.exists(latex_file_path):
            return None, f"LaTeX file not found: {latex_file_path}"

        latex_dir = os.path.dirname(latex_file_path)
        basename = os.path.basename(latex_file_path).replace(".tex", "")

        # Run pdflatex twice for cross-references.
        pdf_exists_after_pass1 = False
        for _run in range(2):
            cmd = [
                "pdflatex",
                "-interaction=nonstopmode",
                "-output-directory", latex_dir,
                latex_file_path,
            ]

            try:
                result = subprocess.run(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    timeout=self._timeout,
                    cwd=latex_dir,
                )

                # Decode bytes with replacement to avoid encoding errors on Windows
                stdout_text = (result.stdout or b"").decode("utf-8", errors="replace")
                stderr_text = (result.stderr or b"").decode("utf-8", errors="replace")

                if result.returncode != 0:
                    # pdflatex on Windows writes details to .log file, not stdout
                    log_file = os.path.join(latex_dir, f"{basename}.log")
                    log_content = ""
                    if os.path.exists(log_file):
                        try:
                            with open(log_file, "r", encoding="utf-8", errors="replace") as lf:
                                log_content = lf.read()
                        except OSError:
                            pass

                    full_log = log_content or stdout_text or stderr_text or "(no output)"
                    error_msg = self._parse_latex_error(full_log)
                    logger.error(
                        "LaTeX compilation failed",
                        extra={
                            "latex_file": latex_file_path,
                            "run": _run + 1,
                            "error": error_msg,
                        },
                    )
                    # Pass 1 failure is always fatal.  Pass 2 failure is only
                    # fatal if pass 1 didn't produce a usable PDF — most
                    # documents are fully readable after a single pass.
                    if _run == 0 or not pdf_exists_after_pass1:
                        return None, f"{error_msg}\n\n--- Full pdflatex output ---\n{full_log}"
                    logger.warning(
                        "Pass-2 pdflatex failed; using PDF from pass 1",
                        extra={"latex_file": latex_file_path},
                    )
                    break

                if _run == 0:
                    pdf_exists_after_pass1 = os.path.exists(
                        os.path.join(latex_dir, f"{basename}.pdf")
                    )

            except subprocess.TimeoutExpired:
                logger.error(
                    "LaTeX compilation timeout",
                    extra={"latex_file": latex_file_path},
                )
                return None, "pdflatex compilation timed out"
            except OSError as exc:
                logger.error(
                    "pdflatex runtime error",
                    extra={"latex_file": latex_file_path, "error": str(exc)},
                )
                return None, f"pdflatex error: {exc}"

        pdf_path = os.path.join(latex_dir, f"{basename}.pdf")

        if not os.path.exists(pdf_path):
            return None, "PDF file was not generated"

        # Move to output directory if a custom name was requested.
        if output_filename:
            final_path = os.path.join(
                self.output_dir, f"{output_filename}.pdf"
            )
            # Avoid same-file copy (raises WinError 32 on Windows).
            if os.path.abspath(pdf_path) != os.path.abspath(final_path):
                shutil.copy2(pdf_path, final_path)
            pdf_path = final_path

        self._cleanup_aux_files(latex_dir, basename)
        return pdf_path, None

    # ── Private helpers ──────────────────────────────────────────

    @staticmethod
    def _check_pdflatex() -> bool:
        """Return ``True`` if *pdflatex* is available on ``PATH``."""
        try:
            subprocess.run(
                ["pdflatex", "--version"],
                capture_output=True,
                check=True,
            )
            return True
        except (subprocess.CalledProcessError, FileNotFoundError):
            return False

    @staticmethod
    def _parse_latex_error(output: str) -> str:
        """Extract a human-readable error message from *pdflatex* stdout."""
        if not output:
            return "pdflatex produced no output. Check that pdflatex is installed and the .tex file is valid."
        lines = output.split("\n")

        for i, line in enumerate(lines):
            if "! LaTeX Error:" in line:
                return "\n".join(lines[i : i + 3])

        for line in lines:
            stripped = line.strip()
            if stripped.startswith("!"):
                return stripped

        return "pdflatex compilation failed. Check LaTeX syntax."

    @staticmethod
    def _cleanup_aux_files(directory: str, basename: str) -> None:
        """Remove auxiliary files generated by *pdflatex*."""
        for ext in _AUX_EXTENSIONS:
            filepath = os.path.join(directory, f"{basename}{ext}")
            try:
                os.remove(filepath)
            except FileNotFoundError:
                pass
            except OSError as exc:
                logger.warning(
                    "Failed to remove LaTeX aux file",
                    extra={"filepath": filepath, "error": str(exc)},
                )