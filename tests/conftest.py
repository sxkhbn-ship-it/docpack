"""Pytest fixtures that dynamically generate real DOCX, XLSX, PPTX, HTML, CSV, and TXT files."""

from __future__ import annotations

from pathlib import Path

import openpyxl
import pytest
from docx import Document
from pptx import Presentation


@pytest.fixture()
def sample_docs_dir(tmp_path: Path) -> Path:
    """Create a temporary folder containing realistic multi-format sample documents."""
    docs = tmp_path / "docs"
    docs.mkdir()

    # 1. DOCX with heading, paragraph, and table
    docx_path = docs / "brief.docx"
    doc = Document()
    doc.add_heading("Project Alpha Brief", level=1)
    doc.add_paragraph("Lightweight offline document conversion for LLM pipelines.")
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Metric"
    table.cell(0, 1).text = "Value"
    table.cell(1, 0).text = "Latency"
    table.cell(1, 1).text = "12ms"
    doc.save(str(docx_path))

    # 2. XLSX with two sheets (one data sheet, one empty sheet)
    xlsx_path = docs / "budget.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "Q1"
    ws.append(["Item", "Cost", ""])
    ws.append(["Compute", 120, None])
    ws.append(["Storage", 45, None])
    wb.create_sheet("EmptySheet")
    wb.save(str(xlsx_path))

    # 3. PPTX with title, body, and speaker notes
    pptx_path = docs / "deck.pptx"
    prs = Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = "Architecture Overview"
    slide.placeholders[1].text = "Zero PyTorch dependencies"
    slide.notes_slide.notes_text_frame.text = "Mention offline privacy."
    prs.save(str(pptx_path))

    # 4. HTML with boilerplate nav/script + real content
    html_path = docs / "guide.html"
    html_path.write_text(
        """<html><body>
        <nav>Skip this nav</nav>
        <script>console.log('ignore');</script>
        <h1>User Guide</h1>
        <p>Clean Markdown output.</p>
        <table><tr><th>Key</th><th>Val</th></tr><tr><td>Mode</td><td>Offline</td></tr></table>
        </body></html>""",
        encoding="utf-8",
    )

    # 5. CSV
    csv_path = docs / "metrics.csv"
    csv_path.write_text("name,score\nalpha,98\nbeta,95\n", encoding="utf-8")

    # 6. Noisy TXT with CJK line breaks and page numbers
    txt_path = docs / "notes.txt"
    txt_path.write_text(
        "这是一个测试段落，用来验证中文\n断行能否被自动修复。\n\n- 1 -\n\n\n\nSecond paragraph.",
        encoding="utf-8",
    )

    return docs
