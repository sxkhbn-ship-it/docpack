"""Security, real-PDF, subprocess MCP, and edge-case tests for docpack."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from pypdf import PdfWriter

from docpack import PackOptions, convert_file, pack_directory
from docpack.mcp_server import handle_jsonrpc_message
from docpack.models import DocumentResult
from docpack.packer import _render_document_block
from docpack.tokenizer import chunk_markdown, estimate_tokens
from docpack.web import _sanitize_filename


def _write_minimal_pdf(path: Path, pages_text: list[str], password: str | None = None) -> None:
    """Create a real multi-page PDF using pure pypdf/reportlab-free content stream."""
    writer = PdfWriter()
    for text in pages_text:
        page = writer.add_blank_page(width=612, height=792)
        # Add standard Helvetica font + simple text lines
        from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

        font_dict = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }
        )
        font_ref = writer._add_object(font_dict)
        resources = DictionaryObject(
            {NameObject("/Font"): DictionaryObject({NameObject("/F1"): font_ref})}
        )
        page[NameObject("/Resources")] = resources

        y = 750
        ops = ["BT", "/F1 12 Tf"]
        for line in text.splitlines():
            escaped = line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            ops.append(f"1 0 0 1 50 {y} Tm ({escaped}) Tj")
            y -= 20
        ops.append("ET")

        stream = DecodedStreamObject()
        stream.set_data("\n".join(ops).encode("latin-1"))
        page[NameObject("/Contents")] = writer._add_object(stream)

    if password:
        writer.encrypt(password)

    with path.open("wb") as f:
        writer.write(f)


def test_real_multipage_pdf_header_footer_stripping(tmp_path: Path) -> None:
    pdf_path = tmp_path / "quarterly.pdf"
    _write_minimal_pdf(
        pdf_path,
        [
            "ACME INTERNAL REPORT\nRevenue grew 25 percent in Q1.\nPage 1 of 3",
            "ACME INTERNAL REPORT\nOperating costs dropped 10 percent.\nPage 2 of 3",
            "ACME INTERNAL REPORT\nNet margin reached record highs.\nPage 3 of 3",
        ],
    )
    doc = convert_file(pdf_path)
    assert doc.file_type == "pdf"
    assert doc.page_count == 3
    assert "ACME INTERNAL REPORT" not in doc.markdown
    assert "Page 1 of 3" not in doc.markdown
    assert "Revenue grew 25 percent in Q1." in doc.markdown
    assert "Net margin reached record highs." in doc.markdown
    assert doc.tokens_saved > 0


def test_encrypted_pdf_gives_clean_error(tmp_path: Path) -> None:
    pdf_path = tmp_path / "secret.pdf"
    _write_minimal_pdf(pdf_path, ["Top secret"], password="my-password")
    with pytest.raises(ValueError, match="password-protected"):
        convert_file(pdf_path)


def test_symlink_traversal_is_blocked(tmp_path: Path) -> None:
    outside_secret = tmp_path / "outside_secret.txt"
    outside_secret.write_text("SECRET_TOKEN_12345", encoding="utf-8")

    docs_dir = tmp_path / "docs"
    docs_dir.mkdir()
    (docs_dir / "safe.txt").write_text("Public note.", encoding="utf-8")

    link_path = docs_dir / "escape.txt"
    try:
        link_path.symlink_to(outside_secret)
    except OSError:
        pytest.skip("Symlinks not supported in this environment")

    result = pack_directory(docs_dir)
    assert len(result.documents) == 1
    assert "SECRET_TOKEN_12345" not in result.chunks[0].content


def test_xml_output_is_strictly_valid_with_special_and_control_chars(tmp_path: Path) -> None:
    # Double-quote is an illegal filename character on Windows, so the
    # on-disk fixture uses other XML-special characters that every OS allows.
    weird_file = tmp_path / "a&b'c.txt"
    weird_file.write_text("Hello <script>&\x00\x0b\x0cworld</script>", encoding="utf-8")

    result = pack_directory(tmp_path, options=PackOptions(output_format="xml"))
    xml_str = result.chunks[0].content
    root = ET.fromstring(xml_str)
    assert root.tag == "documents"
    doc_elem = root.find("document")
    assert doc_elem is not None
    assert "Hello <script>&world</script>" in (doc_elem.text or "")
    assert "a&b'c.txt" in doc_elem.attrib.get("path", "")


def test_xml_escapes_quotes_and_ampersands_in_paths() -> None:
    """Regression: quote characters in relative_path must be escaped even if the OS cannot create such a file."""
    doc = DocumentResult(
        path=r'C:\tmp\a&b"c.txt',
        relative_path='a&b"c.txt',
        file_type="txt",
        markdown="Hello <script>&world</script>",
        raw_tokens=10,
        clean_tokens=8,
    )
    block = _render_document_block(doc, "xml", include_metadata=True)
    root = ET.fromstring(f"<documents>{block}</documents>")
    doc_elem = root.find("document")
    assert doc_elem is not None
    assert doc_elem.attrib["path"] == 'a&b"c.txt'
    assert "Hello <script>&world</script>" in (doc_elem.text or "")


def test_oversized_single_line_strictly_respects_max_tokens() -> None:
    huge_line = "word " * 500
    chunks = chunk_markdown(huge_line, max_tokens=40)
    assert len(chunks) > 5
    for chunk in chunks:
        assert estimate_tokens(chunk) <= 40


def test_gbk_chinese_text_and_corrupted_file_graceful_skip(tmp_path: Path) -> None:
    gbk_file = tmp_path / "legacy_gbk.txt"
    gbk_file.write_bytes("这是一份GBK编码的旧文档。".encode("gb18030"))

    bad_docx = tmp_path / "corrupted.docx"
    bad_docx.write_bytes(b"not a real zip or docx file")

    result = pack_directory(tmp_path)
    assert len(result.documents) == 1
    assert "这是一份GBK编码的旧文档。" in result.documents[0].markdown
    assert len(result.skipped_files) == 1
    assert "corrupted.docx" in result.skipped_files[0]["path"]


def test_mcp_sandbox_and_malformed_requests(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    allowed = tmp_path / "allowed"
    allowed.mkdir()
    allowed_file = allowed / "ok.txt"
    allowed_file.write_text("Allowed content", encoding="utf-8")

    blocked_file = tmp_path / "blocked.txt"
    blocked_file.write_text("Blocked content", encoding="utf-8")

    monkeypatch.setenv("DOCPACK_ALLOWED_DIRS", str(allowed))

    # Non-dict JSON-RPC payload should not crash
    bad_resp = handle_jsonrpc_message(["not", "an", "object"])
    assert bad_resp is not None
    assert bad_resp["error"]["code"] == -32600

    # Allowed file succeeds
    ok_resp = handle_jsonrpc_message(
        {
            "jsonrpc": "2.0",
            "id": 10,
            "method": "tools/call",
            "params": {"name": "convert_file", "arguments": {"path": str(allowed_file)}},
        }
    )
    assert ok_resp is not None
    assert ok_resp["result"]["isError"] is False

    # Outside file is denied
    denied_resp = handle_jsonrpc_message(
        {
            "jsonrpc": "2.0",
            "id": 11,
            "method": "tools/call",
            "params": {"name": "convert_file", "arguments": {"path": str(blocked_file)}},
        }
    )
    assert denied_resp is not None
    assert denied_resp["result"]["isError"] is True
    assert "Access denied" in denied_resp["result"]["content"][0]["text"]


def test_mcp_real_subprocess_stdio() -> None:
    env = {**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1] / "src")}
    payload = (
        json.dumps({"jsonrpc": "2.0", "id": 1, "method": "initialize"}) + "\n"
        + json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}) + "\n"
    )
    proc = subprocess.run(
        [sys.executable, "-m", "docpack", "mcp"],
        input=payload,
        text=True,
        capture_output=True,
        env=env,
        timeout=10,
        check=True,
    )
    lines = [line for line in proc.stdout.splitlines() if line.strip()]
    assert len(lines) == 2
    assert json.loads(lines[0])["result"]["serverInfo"]["name"] == "docpack"
    assert len(json.loads(lines[1])["result"]["tools"]) == 3


def test_web_filename_sanitization() -> None:
    assert _sanitize_filename("../../etc/passwd") == "passwd"
    assert _sanitize_filename("..") == "document.txt"
    assert _sanitize_filename("") == "document.txt"
    assert _sanitize_filename("2026年 财务报告 (最终).pdf") == "2026年_财务报告_最终_.pdf"


def test_relative_path_uses_posix_separators(tmp_path: Path) -> None:
    """relative_path must use forward slashes even on Windows."""
    nested = tmp_path / "nested" / "dir"
    nested.mkdir(parents=True)
    note = nested / "note.txt"
    note.write_text("hello", encoding="utf-8")
    doc = convert_file(note, base_dir=tmp_path)
    assert "\\" not in doc.relative_path
    assert doc.relative_path == "nested/dir/note.txt"
