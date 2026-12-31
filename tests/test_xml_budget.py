"""XML packing must preserve whole documents within the serialized budget."""

import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from click.testing import CliRunner

from docpack.cli import main
from docpack.mcp_server import handle_tool_call
from docpack.models import PackOptions
from docpack.packer import pack_paths
from docpack.tokenizer import estimate_tokens


def test_xml_exact_budget_and_escaping(tmp_path: Path) -> None:
    paths = [tmp_path / f"{name}&.txt" for name in "abc"]
    for path in paths:
        path.write_text("A & B <中文>", encoding="utf-8")

    def pack(limit: int | None, count: int = 3):
        opts = PackOptions(output_format="xml", max_tokens=limit)
        return pack_paths(paths[:count], options=opts, base_dir=tmp_path).chunks

    limit = estimate_tokens(pack(None, 2)[0].content)
    chunks = pack(limit)
    assert [len(c.source_files) for c in chunks] == [2, 1]
    assert chunks[0].tokens == limit
    names = []
    for chunk in chunks:
        assert estimate_tokens(chunk.content) == chunk.tokens <= limit
        root = ET.fromstring(chunk.content)
        assert root.tag == "documents"
        for node in root:
            names.append(node.attrib["path"])
            assert (node.text or "").strip() == "A & B <中文>"
    assert names == [p.name for p in paths]
    assert len(pack(limit - 1, 2)) == 2


def test_oversized_xml_fails_before_output(tmp_path: Path) -> None:
    small = tmp_path / "a.txt"
    small.write_text("ok", encoding="utf-8")
    big = tmp_path / "b.txt"
    big.write_text("alpha " * 200 + "END_SENTINEL", encoding="utf-8")
    opts = PackOptions(output_format="xml", max_tokens=100)
    with pytest.raises(ValueError, match="b.txt"):
        pack_paths([small, big], options=opts)

    out = tmp_path / "out"
    result = CliRunner().invoke(
        main, ["pack", str(tmp_path), "--format", "xml", "--max-tokens", "100", "-o", str(out)]
    )
    assert result.exit_code != 0
    assert "b.txt" in result.output and not out.exists()
    response = handle_tool_call(
        "pack_directory", {"directory": str(tmp_path), "output_format": "xml", "max_tokens": 100}
    )
    assert response["isError"] and "b.txt" in response["content"][0]["text"]
