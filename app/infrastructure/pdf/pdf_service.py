"""infrastructure/pdf/pdf_service.py — PDF generation service.

Complete pipeline: Jinja (with embedded Pandoc filters) → LaTeX → PDF

Orchestrates:
1. JinjaEngine — renders Journal data and HTML directly into a .tex file
2. LaTeXCompiler — compiles LaTeX to PDF
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import time
from typing import Optional

from flask import current_app

from app.models import Journal, Experiment
from app.core.logging_config import get_logger
from app.core.pdf_validators import validate_experiment
from .engines.jinja_engine import JinjaEngine
from .engines.latex_compiler import LaTeXCompiler

logger = get_logger(__name__)

# LaTeX intermediate files cleaned up after a successful build.
_INTERMEDIATE_EXTENSIONS: tuple[str, ...] = ('.tex', '.aux', '.log', '.out', '.toc')

class PDFService:
    """
    PDF generation service.
    
    Complete pipeline from database to PDF:
    Journal (DB) → Jinja/Pandoc (.tex) → pdflatex → PDF
    """
    
    def __init__(
        self,
        output_dir: Optional[str] = None,
        template_dir: Optional[str] = None,
        keep_intermediates: bool = False,
    ):
        """
        Initialize PDF service.
        
        Args:
            output_dir: Directory for final PDFs (default: temp)
            template_dir: Path to the directory containing template.tex.j2
            keep_intermediates: Keep .tex and .aux files for debugging
        """
        self.output_dir = output_dir or tempfile.gettempdir()
        self.keep_intermediates = keep_intermediates
        
        # Ensure output directory exists
        os.makedirs(self.output_dir, exist_ok=True)
        
        # ── Robust Template Directory Resolution ──
        # If the app forgets to pass template_dir from the route, resolve it dynamically
        if not template_dir:
            base_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
            template_dir = os.path.join(base_dir, 'templates')

        # Initialize pipeline components
        self.jinja = JinjaEngine(template_dir=template_dir)
        self.latex_compiler = LaTeXCompiler(output_dir=self.output_dir)
    
    def generate_pdf(
        self,
        journal: Journal,
        output_filename: Optional[str] = None,
        experiments: Optional[list] = None,
    ) -> tuple[Optional[str], Optional[str]]:
        """
        Generate PDF from journal.
        
        Complete pipeline:
        1. Render Jinja to .tex
        2. Compile LaTeX → PDF (pdflatex)
        
        Args:
            journal: Journal to render
            output_filename: Optional output filename (without .pdf)
            
        Returns:
            Tuple of (pdf_path, error_message)
            - pdf_path: Path to generated PDF (None if failed)
            - error_message: Error description (None if success)
        """
        # Default filename
        if not output_filename:
            output_filename = f'journal_{journal.id}'

        start_time = time.time()

        # ── Validation ────────────────────────────────────────────────────
        experiments_to_render = experiments if experiments is not None else journal.experiments
        if current_app.config.get("PDF_STRICT_VALIDATION", True):
            for exp in experiments_to_render:
                is_valid, validation_error = validate_experiment(exp)
                if not is_valid:
                    logger.warning(
                        "PDF validation failed",
                        extra={
                            "journal_id": getattr(journal, "id", None),
                            "experiment_id": getattr(exp, "id", None),
                            "error": validation_error,
                        }
                    )
                    return None, f"Validation failed: {validation_error}"

        try:
            # Step 1: Pre-generate matplotlib graphs for tables that have graph enabled
            exp_tables = self._generate_table_graphs(experiments_to_render, output_filename)

            # Step 2: Render the complete .tex file directly using Jinja
            tex_content = self.jinja.render('template.tex.j2', {
                'journal': journal,
                'experiments': experiments_to_render,
                'exp_tables': exp_tables,
            })
            
            # Step 3: Save the .tex file atomically (write to temp, then rename)
            latex_path = os.path.join(self.output_dir, f'{output_filename}.tex')
            tmp_tex_fd, tmp_tex_path = tempfile.mkstemp(
                suffix='.tex', dir=self.output_dir
            )
            try:
                with os.fdopen(tmp_tex_fd, 'w', encoding='utf-8') as f:
                    f.write(tex_content)
                os.replace(tmp_tex_path, latex_path)
            except Exception:
                try:
                    os.unlink(tmp_tex_path)
                except OSError:
                    pass
                raise
            
            # Step 3: Compile LaTeX → PDF (pdflatex)
            pdf_path, latex_error = self.latex_compiler.compile(
                latex_file_path=latex_path,
                output_filename=output_filename,
            )
            
            if latex_error:
                duration = time.time() - start_time
                logger.warning(
                    "PDF generation failed",
                    extra={
                        "journal_id": getattr(journal, "id", None),
                        "duration_sec": round(duration, 2),
                        "status": "failed"
                    }
                )
                return None, f'LaTeX compilation failed: {latex_error}'

            if not pdf_path or not os.path.exists(pdf_path):
                duration = time.time() - start_time
                logger.warning(
                    "PDF generation failed",
                    extra={
                        "journal_id": getattr(journal, "id", None),
                        "duration_sec": round(duration, 2),
                        "status": "failed"
                    }
                )
                return None, 'PDF file was not generated'

            # Clean up intermediate files if not keeping
            if not self.keep_intermediates:
                self._cleanup_intermediates(output_filename)

            duration = time.time() - start_time
            logger.info(
                "PDF generation completed",
                extra={
                    "journal_id": getattr(journal, "id", None),
                    "duration_sec": round(duration, 2),
                    "status": "success"
                }
            )
            return pdf_path, None

        except Exception as e:
            import traceback as _tb
            tb_str = _tb.format_exc()
            logger.error(
                "PDF generation failed",
                extra={
                    "journal_id": getattr(journal, "id", None),
                    "error": str(e)
                }
            )
            return None, f"PDF generation failed: {e}\n\n{tb_str}"
    
    def _generate_table_graphs(self, experiments: list, output_basename: str) -> dict:
        """Generate matplotlib PNG graphs for tables that have graph.enabled = true.

        Args:
            experiments: Experiments whose tables may request graphs.
            output_basename: Base filename used to namespace graph PNGs.

        Returns:
            Dict mapping ``experiment.id`` → parsed tables list (with
            ``graph_path`` injected for tables that have a graph).
        """
        exp_tables: dict = {}
        # Pre-populate every experiment with an empty list so that the Jinja
        # template can safely do exp_tables[exp.id] without a KeyError even
        # when matplotlib is unavailable or an experiment has no graphs.
        for exp in experiments:
            exp_tables[getattr(exp, 'id', None)] = []

        try:
            import matplotlib
            matplotlib.use('Agg')
            import matplotlib.pyplot as plt
        except ImportError:
            logger.warning("matplotlib not installed — table graphs will be skipped in PDF")
            return exp_tables

        upload_folder: str = current_app.config.get("UPLOAD_FOLDER", "")

        for exp in experiments:
            tables: list = json.loads(getattr(exp, 'tables_json', None) or '[]')
            for ti, tbl in enumerate(tables):
                # Resolve a bare filename (user-uploaded ChartJS PNG) to its
                # full absolute path so pdflatex can include it.
                stored_path = tbl.get('graph_path')
                if stored_path:
                    if os.path.isabs(stored_path):
                        # Reject absolute paths — they may reference arbitrary files
                        # on the server (Local File Inclusion).
                        logger.warning(
                            "Table graph path is absolute — blocked",
                            extra={"stored_path": stored_path, "exp_id": getattr(exp, "id", None)},
                        )
                        tbl.pop('graph_path', None)
                    else:
                        # Prevent path traversal: ensure the resolved path stays
                        # inside the configured upload folder.
                        abs_upload = os.path.realpath(upload_folder)
                        candidate = os.path.realpath(os.path.join(upload_folder, stored_path))
                        if not candidate.startswith(abs_upload + os.sep) and candidate != abs_upload:
                            logger.warning(
                                "Table graph path traversal attempt blocked",
                                extra={"stored_path": stored_path, "exp_id": getattr(exp, "id", None)},
                            )
                            tbl.pop('graph_path', None)
                        elif os.path.exists(candidate):
                            tbl['graph_path'] = candidate
                        else:
                            tbl.pop('graph_path', None)
                            logger.warning(
                                "Table graph image not found — skipping",
                                extra={"path": candidate, "exp_id": getattr(exp, "id", None)},
                            )

                self._render_single_graph(tbl, exp, ti, output_basename, plt)
            exp_tables[getattr(exp, 'id', None)] = tables

        return exp_tables

    # ── Graph rendering helpers ──────────────────────────────────────────

    def _render_single_graph(
        self,
        tbl: dict,
        exp: object,
        table_index: int,
        output_basename: str,
        plt,
    ) -> None:
        """Render a single table's graph to a PNG if its config requests one."""
        import matplotlib.pyplot as _plt

        graph_cfg = tbl.get('graph') or {}
        if not graph_cfg.get('enabled'):
            return

        headers = tbl.get('headers') or []
        rows = tbl.get('rows') or []
        if len(headers) < 2 or not rows:
            return

        _MAX_GRAPH_ROWS = 1000
        if len(rows) > _MAX_GRAPH_ROWS:
            logger.warning(
                "Table has too many rows for graph — truncating",
                extra={
                    "exp_id": getattr(exp, "id", None),
                    "table": table_index,
                    "row_count": len(rows),
                    "limit": _MAX_GRAPH_ROWS,
                },
            )
            rows = rows[:_MAX_GRAPH_ROWS]

        x_ci, y_ci = self._parse_graph_column_indices(graph_cfg, headers, exp)
        if x_ci is None:
            return

        xs_labels, ys = self._extract_series(rows, x_ci, y_ci)
        paired = [(x, y) for x, y in zip(xs_labels, ys) if y is not None]
        if not paired:
            return

        try:
            graph_path = self._plot_and_save(
                paired, graph_cfg, headers, x_ci, y_ci, tbl,
                output_basename, exp, table_index, _plt,
            )
            if graph_path:
                tbl['graph_path'] = graph_path
        except Exception as plot_err:
            logger.warning(
                "Graph generation failed for table",
                extra={
                    "exp_id": getattr(exp, "id", None),
                    "table": table_index,
                    "error": str(plot_err),
                },
            )
            _plt.close('all')

    @staticmethod
    def _parse_graph_column_indices(
        graph_cfg: dict, headers: list, exp: object,
    ) -> tuple[Optional[int], Optional[int]]:
        """Extract and validate x/y column indices from graph config."""
        try:
            x_ci = int(graph_cfg.get('x_col') or 0)
            y_ci = int(graph_cfg.get('y_col') or 1)
        except (ValueError, TypeError):
            logger.warning(
                "Invalid x_col/y_col in graph config — skipping table graph",
                extra={"exp_id": getattr(exp, "id", None)},
            )
            return None, None

        if x_ci >= len(headers) or y_ci >= len(headers):
            return None, None
        return x_ci, y_ci

    @staticmethod
    def _extract_series(
        rows: list, x_ci: int, y_ci: int,
    ) -> tuple[list[str], list[Optional[float]]]:
        """Build parallel X-label and Y-value lists from table rows."""
        x_labels: list[str] = []
        y_values: list[Optional[float]] = []
        for row in rows:
            x_labels.append(str(row[x_ci]) if x_ci < len(row) else '')
            raw_y = row[y_ci] if y_ci < len(row) else ''
            try:
                y_values.append(float(raw_y))
            except (ValueError, TypeError):
                y_values.append(None)
        return x_labels, y_values

    def _plot_and_save(
        self,
        paired: list[tuple[str, float]],
        graph_cfg: dict,
        headers: list,
        x_ci: int,
        y_ci: int,
        tbl: dict,
        output_basename: str,
        exp: object,
        table_index: int,
        plt,
    ) -> Optional[str]:
        """Create a matplotlib figure and save it as a PNG.

        Returns:
            File path of the saved PNG, or *None* if nothing was plotted.
        """
        xs_clean = [p[0] for p in paired]
        ys_clean = [p[1] for p in paired]
        xs = list(range(len(xs_clean)))

        fig, ax = plt.subplots(figsize=(6, 3.5))
        try:
            chart_type = graph_cfg.get('type', 'line')
            if chart_type == 'bar':
                ax.bar(xs, ys_clean, color='#0d9488', alpha=0.75)
            else:
                ax.plot(xs, ys_clean, marker='o', color='#0d9488',
                        linewidth=1.8, markersize=4)

            ax.set_xticks(xs)
            ax.set_xticklabels(xs_clean, rotation=30, ha='right', fontsize=8)
            ax.set_xlabel(headers[x_ci] if x_ci < len(headers) else '', fontsize=9)
            ax.set_ylabel(headers[y_ci] if y_ci < len(headers) else '', fontsize=9)
            tbl_title = tbl.get('title') or ''
            if tbl_title:
                ax.set_title(tbl_title, fontsize=10)
            ax.tick_params(axis='y', labelsize=8)
            fig.tight_layout()

            graph_filename = (
                f'{output_basename}_graph_{getattr(exp, "id", table_index)}_{table_index}.png'
            )
            graph_path = os.path.join(self.output_dir, graph_filename)
            fig.savefig(graph_path, dpi=150, bbox_inches='tight')
            logger.info("Graph generated", extra={"path": graph_path})
            return graph_path
        finally:
            plt.close(fig)

    def _cleanup_intermediates(self, basename: str) -> None:
        """Remove intermediate LaTeX build files.

        Args:
            basename: Base filename (without extension).
        """
        for ext in _INTERMEDIATE_EXTENSIONS:
            filepath = os.path.join(self.output_dir, f'{basename}{ext}')
            try:
                os.remove(filepath)
            except FileNotFoundError:
                pass
            except OSError as e:
                logger.warning(
                    "Intermediate file cleanup failed",
                    extra={"file": filepath, "error": str(e)},
                )
    
    def check_dependencies(self) -> dict[str, bool]:
        """
        Check if required tools are installed.
        
        Returns:
            Dict of {tool_name: is_installed}
        """
        def is_installed(cmd: str) -> bool:
            try:
                subprocess.run(
                    [cmd, '--version'],
                    capture_output=True,
                    check=True,
                )
                return True
            except (subprocess.CalledProcessError, FileNotFoundError):
                return False
        
        # We still check for pandoc because pypandoc relies on the system binary
        pandoc_ready = is_installed('pandoc')
        pdflatex_ready = is_installed('pdflatex')
        
        return {
            'pandoc': pandoc_ready,
            'pdflatex': pdflatex_ready,
            'ready': pandoc_ready and pdflatex_ready
        }