"""Lightweight, zero-PyTorch parsers for PDF, DOCX, XLSX, PPTX, HTML, CSV, and text."""

from __future__ import annotations

import csv
from pathlib import Path
from typing import Any

from bs4 import BeautifulSoup, Tag

SUPPORTED_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".pdf",
        ".docx",
        ".xlsx",
        ".pptx",
        ".html",
        ".htm",
        ".csv",
        ".tsv",
        ".md",
        ".markdown",
        ".txt",
        ".json",
        ".yaml",
        ".yml",
        ".xml",
    }
)


def _format_markdown_table(rows: list[list[str]]) -> str:
    """Render a 2D list of strings as a clean GitHub-Flavored Markdown table."""
    cleaned_rows: list[list[str]] = []
    for row in rows:
        cells = [
            " ".join(str(cell or "").replace("|", "\\|").splitlines()).strip()
            for cell in row
        ]
        if any(cells):
            cleaned_rows.append(cells)

    if not cleaned_rows:
        return ""

    col_count = max(len(r) for r in cleaned_rows)
    padded = [r + [""] * (col_count - len(r)) for r in cleaned_rows]

    header = "| " + " | ".join(padded[0]) + " |"
    separator = "| " + " | ".join(["---"] * col_count) + " |"
    body = ["| " + " | ".join(r) + " |" for r in padded[1:]]
    return "\n".join([header, separator, *body])


def _is_inside_bboxes(obj: dict[str, Any], bboxes: list[tuple[float, float, float, float]]) -> bool:
    """Return True if a pdfplumber character object lies within any table bounding box."""
    x0 = float(obj.get("x0", 0.0))
    top = float(obj.get("top", 0.0))
    x1 = float(obj.get("x1", 0.0))
    bottom = float(obj.get("bottom", 0.0))
    cx = (x0 + x1) / 2.0
    cy = (top + bottom) / 2.0
    for bx0, btop, bx1, bbottom in bboxes:
        if bx0 <= cx <= bx1 and btop <= cy <= bbottom:
            return True
    return False


def parse_pdf(path: Path) -> tuple[list[str], list[str]]:
    """Extract per-page text and tables from PDF without duplicating table text."""
    warnings: list[str] = []
    pages: list[str] = []

    # Fast check for encrypted PDFs via pypdf so error messages are explicit
    try:
        from pypdf import PdfReader

        reader = PdfReader(str(path))
        if reader.is_encrypted:
            try:
                if reader.decrypt("") == 0:
                    raise ValueError("PDF is password-protected and cannot be read without a password.")
            except ValueError:
                raise
            except Exception as exc:
                raise ValueError("PDF is password-protected and cannot be read without a password.") from exc
    except ValueError:
        raise
    except Exception:  # noqa: BLE001, S110
        # Let pdfplumber or fallback handle other PDF quirks
        pass

    try:
        import pdfplumber

        with pdfplumber.open(path) as pdf:
            for page in pdf.pages:
                found_tables = page.find_tables() or []
                table_bboxes = [t.bbox for t in found_tables if t.bbox]

                if table_bboxes:
                    non_table_page = page.filter(
                        lambda obj, bboxes=table_bboxes: not _is_inside_bboxes(obj, bboxes)
                    )
                    text = (non_table_page.extract_text() or "").strip()
                else:
                    text = (page.extract_text() or "").strip()

                parts: list[str] = []
                if text:
                    parts.append(text)

                for table_obj in found_tables:
                    raw_table = table_obj.extract() or []
                    if len(raw_table) >= 2:
                        md_table = _format_markdown_table(
                            [[cell or "" for cell in row] for row in raw_table if row]
                        )
                        if md_table:
                            parts.append(md_table)

                pages.append("\n\n".join(parts))
        return pages, warnings
    except ValueError:
        raise
    except Exception as exc:  # noqa: BLE001
        warnings.append(f"pdfplumber fallback to pypdf: {exc}")

    from pypdf import PdfReader

    reader = PdfReader(str(path))
    for page in reader.pages:
        pages.append((page.extract_text() or "").strip())
    return pages, warnings


def parse_docx(path: Path) -> tuple[list[str], list[str]]:
    """Extract headings, paragraphs, and tables in document order from a DOCX file."""
    from docx import Document
    from docx.oxml.table import CT_Tbl
    from docx.oxml.text.paragraph import CT_P
    from docx.table import Table
    from docx.text.paragraph import Paragraph

    doc = Document(str(path))
    blocks: list[str] = []

    for child in doc.element.body.iterchildren():
        if isinstance(child, CT_P):
            para = Paragraph(child, doc)
            text = para.text.strip()
            if not text:
                continue
            style_name = (para.style.name or "").lower() if para.style else ""
            if style_name.startswith("heading"):
                digits = "".join(ch for ch in style_name if ch.isdigit())
                level = min(6, max(1, int(digits))) if digits else 2
                blocks.append(f"{'#' * level} {text}")
            elif "title" in style_name:
                blocks.append(f"# {text}")
            elif "list bullet" in style_name:
                blocks.append(f"- {text}")
            elif "list number" in style_name:
                blocks.append(f"1. {text}")
            else:
                blocks.append(text)
        elif isinstance(child, CT_Tbl):
            table = Table(child, doc)
            rows = [[cell.text.strip() for cell in row.cells] for row in table.rows]
            md_table = _format_markdown_table(rows)
            if md_table:
                blocks.append(md_table)

    return ["\n\n".join(blocks)], []


def parse_xlsx(path: Path) -> tuple[list[str], list[str]]:
    """Extract non-empty worksheets from an Excel workbook as Markdown tables."""
    import openpyxl

    wb = openpyxl.load_workbook(str(path), data_only=True, read_only=True)
    sections: list[str] = []
    try:
        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            rows: list[list[str]] = []
            for row in ws.iter_rows(values_only=True):
                str_row = ["" if v is None else str(v).strip() for v in row]
                if any(str_row):
                    rows.append(str_row)
            if not rows:
                continue
            max_col = max(
                (idx for r in rows for idx, val in enumerate(r) if val),
                default=-1,
            )
            trimmed = [r[: max_col + 1] for r in rows]
            md_table = _format_markdown_table(trimmed)
            if md_table:
                sections.append(f"## Sheet: {sheet_name}\n\n{md_table}")
    finally:
        wb.close()

    return ["\n\n".join(sections)], []


def parse_pptx(path: Path) -> tuple[list[str], list[str]]:
    """Extract slide titles, text, tables, and speaker notes from a PPTX deck."""
    from pptx import Presentation

    prs = Presentation(str(path))
    slides_md: list[str] = []

    for idx, slide in enumerate(prs.slides, start=1):
        parts: list[str] = [f"## Slide {idx}"]
        for shape in slide.shapes:
            if shape.has_text_frame:
                for para in shape.text_frame.paragraphs:
                    text = para.text.strip()
                    if text:
                        parts.append(text)
            if shape.has_table:
                rows = [
                    [cell.text.strip() for cell in row.cells]
                    for row in shape.table.rows
                ]
                md_table = _format_markdown_table(rows)
                if md_table:
                    parts.append(md_table)
        if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
            notes = slide.notes_slide.notes_text_frame.text.strip()
            if notes:
                parts.append(f"> Speaker Notes: {notes}")
        slides_md.append("\n\n".join(parts))

    return slides_md, []


def parse_html(path: Path) -> tuple[list[str], list[str]]:
    """Strip boilerplate tags and convert HTML into clean Markdown."""
    raw = _read_text_with_fallback(path)
    soup = BeautifulSoup(raw, "html.parser")
    for tag in soup(["script", "style", "noscript", "nav", "footer", "svg"]):
        tag.decompose()

    root = soup.body or soup
    blocks: list[str] = []

    for elem in root.find_all(["h1", "h2", "h3", "h4", "h5", "h6", "p", "li", "pre", "table"]):
        if not isinstance(elem, Tag):
            continue
        if elem.name != "table" and elem.find_parent("table") is not None:
            continue
        if elem.name == "table":
            rows = []
            for tr in elem.find_all("tr"):
                cells = [c.get_text(" ", strip=True) for c in tr.find_all(["th", "td"])]
                if cells:
                    rows.append(cells)
            md_table = _format_markdown_table(rows)
            if md_table:
                blocks.append(md_table)
        elif elem.name.startswith("h") and len(elem.name) == 2:
            level = int(elem.name[1])
            text = elem.get_text(" ", strip=True)
            if text:
                blocks.append(f"{'#' * level} {text}")
        elif elem.name == "li":
            text = elem.get_text(" ", strip=True)
            if text:
                blocks.append(f"- {text}")
        elif elem.name == "pre":
            code = elem.get_text().strip("\n")
            if code.strip():
                blocks.append(f"```\n{code}\n```")
        else:
            text = elem.get_text(" ", strip=True)
            if text:
                blocks.append(text)

    if not blocks:
        fallback = root.get_text("\n", strip=True)
        return [fallback], []
    return ["\n\n".join(blocks)], []


def parse_csv(path: Path, delimiter: str = ",") -> tuple[list[str], list[str]]:
    """Parse CSV or TSV into a Markdown table."""
    raw = _read_text_with_fallback(path)
    reader = csv.reader(raw.splitlines(), delimiter=delimiter)
    rows = [row for row in reader if any(cell.strip() for cell in row)]
    return [_format_markdown_table(rows)], []


def _read_text_with_fallback(path: Path) -> str:
    """Read text file supporting UTF-8, UTF-8-SIG, GB18030, and Latin-1 fallback."""
    data = path.read_bytes()
    for encoding in ("utf-8-sig", "utf-8", "gb18030", "latin-1"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def parse_file(path: Path) -> tuple[list[str], str, list[str]]:
    """Dispatch parsing based on file extension."""
    ext = path.suffix.lower()
    if ext == ".pdf":
        pages, warnings = parse_pdf(path)
        return pages, "pdf", warnings
    if ext == ".docx":
        pages, warnings = parse_docx(path)
        return pages, "docx", warnings
    if ext == ".xlsx":
        pages, warnings = parse_xlsx(path)
        return pages, "xlsx", warnings
    if ext == ".pptx":
        pages, warnings = parse_pptx(path)
        return pages, "pptx", warnings
    if ext in {".html", ".htm"}:
        pages, warnings = parse_html(path)
        return pages, "html", warnings
    if ext == ".csv":
        pages, warnings = parse_csv(path, delimiter=",")
        return pages, "csv", warnings
    if ext == ".tsv":
        pages, warnings = parse_csv(path, delimiter="\t")
        return pages, "tsv", warnings
    if ext in SUPPORTED_EXTENSIONS:
        return [_read_text_with_fallback(path)], ext.lstrip("."), []
    raise ValueError(f"Unsupported file extension: {ext or '(none)'}")
