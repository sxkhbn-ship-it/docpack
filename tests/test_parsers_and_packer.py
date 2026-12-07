"""Unit tests for all document parsers and directory packer."""

from pathlib import Path

from docpack import PackOptions, convert_file, pack_directory
from docpack.tokenizer import chunk_markdown, estimate_tokens


def test_convert_docx(sample_docs_dir: Path) -> None:
    res = convert_file(sample_docs_dir / "brief.docx")
    assert res.file_type == "docx"
    assert "# Project Alpha Brief" in res.markdown
    assert "| Metric | Value |" in res.markdown
    assert "| Latency | 12ms |" in res.markdown


def test_convert_xlsx(sample_docs_dir: Path) -> None:
    res = convert_file(sample_docs_dir / "budget.xlsx")
    assert res.file_type == "xlsx"
    assert "## Sheet: Q1" in res.markdown
    assert "| Compute | 120 |" in res.markdown
    assert "EmptySheet" not in res.markdown


def test_convert_pptx(sample_docs_dir: Path) -> None:
    res = convert_file(sample_docs_dir / "deck.pptx")
    assert res.file_type == "pptx"
    assert "## Slide 1" in res.markdown
    assert "Architecture Overview" in res.markdown
    assert "Mention offline privacy." in res.markdown


def test_convert_html_and_csv(sample_docs_dir: Path) -> None:
    html_res = convert_file(sample_docs_dir / "guide.html")
    assert "Skip this nav" not in html_res.markdown
    assert "console.log" not in html_res.markdown
    assert "# User Guide" in html_res.markdown
    assert "| Mode | Offline |" in html_res.markdown

    csv_res = convert_file(sample_docs_dir / "metrics.csv")
    assert "| alpha | 98 |" in csv_res.markdown


def test_pack_directory_formats_and_chunking(sample_docs_dir: Path) -> None:
    md_pack = pack_directory(sample_docs_dir, options=PackOptions(output_format="markdown"))
    assert len(md_pack.documents) == 6
    assert len(md_pack.chunks) == 1
    assert "中文断行能否被自动修复。" in md_pack.chunks[0].content

    xml_pack = pack_directory(sample_docs_dir, options=PackOptions(output_format="xml"))
    assert "<documents>" in xml_pack.chunks[0].content
    assert "<document path=" in xml_pack.chunks[0].content

    budget_pack = pack_directory(sample_docs_dir, options=PackOptions(max_tokens=40))
    assert len(budget_pack.chunks) > 1


def test_tokenizer_cjk_and_chunking() -> None:
    assert estimate_tokens("Hello world") > 0
    assert estimate_tokens("你好世界，这是一个测试") > 0
    long_text = "\n\n".join(f"Paragraph {i} with some sample content." for i in range(30))
    chunks = chunk_markdown(long_text, max_tokens=50)
    assert len(chunks) > 1
