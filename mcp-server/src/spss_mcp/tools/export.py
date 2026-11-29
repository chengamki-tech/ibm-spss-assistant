"""Output export tools.

``html`` and ``txt`` are written from the output this session captured, so they
work in every SPSS mode. The other formats use ``OUTPUT EXPORT``, which needs an
SPSS Viewer document and may be unavailable when SPSS runs headless through
Python Integration.
"""

from __future__ import annotations

from pathlib import Path

from ..validation import data_path
from ..spss_engine import SPSSError

# format -> (OUTPUT EXPORT subcommand, contents, uses DOCUMENTFILE)
_VIEWER = {
    "doc": ("DOC", "VISIBLE", True),
    "docx": ("DOC", "VISIBLE", True),
    "pdf": ("PDF", "VISIBLE", True),
    "xlsx": ("XLSX", "VISIBLE", True),
    "png": ("PNG", "ALL", False),
    "emf": ("EMF", "ALL", False),
}
_CHARTS = {"png", "emf"}


def _viewer_export(engine, fmt, file_path):
    sub, contents, document = _VIEWER[fmt]
    path = data_path(file_path, output=True)
    if document:
        target = f"/{sub} DOCUMENTFILE='{path}'"
    else:
        # Images are written as <root><suffix>.<ext>; strip the extension for IMAGEROOT.
        root = Path(path).with_suffix("").as_posix() if Path(path).suffix else path
        target = f"/{sub} IMAGEROOT='{root}'"
    syntax = f"OUTPUT EXPORT\n  /CONTENTS EXPORT={contents}\n  {target}."
    try:
        engine.execute(syntax, capture=False)
    except SPSSError as exc:
        raise SPSSError(
            f"{exc}\n\nOUTPUT EXPORT needs an SPSS Viewer, which headless Python Integration "
            "may not provide. Use format 'html' or 'txt' instead.") from exc
    return path


def export_output(engine, format: str, file_path: str) -> str:
    """Export the output of this session.

    html/txt: written from captured output (always available).
    doc/docx/pdf/xlsx/png/emf: SPSS OUTPUT EXPORT (requires a Viewer).
    """
    fmt = format.lower().strip()
    if fmt in {"html", "txt"}:
        path = data_path(file_path, output=True).replace("''", "'")
        engine.export_log(path, fmt)
        return f"Output exported to: {path} ({fmt})"
    if fmt not in _VIEWER:
        raise SPSSError("Unsupported format. Use html, txt, doc, docx, pdf, xlsx, png or emf.")
    path = _viewer_export(engine, fmt, file_path)
    return f"Output exported to: {path} ({fmt})"


def export_chart(engine, format: str, file_path: str) -> str:
    """Export charts from the Viewer as image files (png or emf)."""
    fmt = format.lower().strip()
    if fmt not in _CHARTS:
        raise SPSSError("Chart export supports png and emf only.")
    path = _viewer_export(engine, fmt, file_path)
    return f"Charts exported with file root: {path}"


def clear_output(engine) -> str:
    """Forget captured output and close Viewer documents where available."""
    cleared = engine.clear_log()
    try:
        engine.execute("OUTPUT CLOSE ALL.", capture=False)
    except SPSSError:
        pass  # No Viewer in headless mode; the captured log is already cleared.
    return f"Output cleared ({cleared} captured blocks)."
