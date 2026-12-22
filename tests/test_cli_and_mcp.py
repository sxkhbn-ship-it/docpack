"""Tests for Click CLI commands and zero-dependency MCP stdio handlers."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

from click.testing import CliRunner

from docpack.cli import main
from docpack.mcp_server import handle_jsonrpc_message


def test_cli_convert_and_pack_json(sample_docs_dir: Path, tmp_path: Path) -> None:
    runner = CliRunner()

    res_convert = runner.invoke(main, ["convert", str(sample_docs_dir / "brief.docx"), "--json"])
    assert res_convert.exit_code == 0
    data = json.loads(res_convert.output)
    assert data["file_type"] == "docx"
    assert "Project Alpha Brief" in data["markdown"]

    out_dir = tmp_path / "packed_out"
    res_pack = runner.invoke(
        main,
        ["pack", str(sample_docs_dir), "--max-tokens", "60", "-o", str(out_dir), "--json"],
    )
    assert res_pack.exit_code == 0
    pack_data = json.loads(res_pack.output)
    assert pack_data["file_count"] == 6
    assert pack_data["chunk_count"] >= 2
    assert (out_dir / "chunk_001.md").exists()

    res_inspect = runner.invoke(main, ["inspect", str(sample_docs_dir), "--json"])
    assert res_inspect.exit_code == 0
    inspect_data = json.loads(res_inspect.output)
    assert inspect_data["file_count"] == 6


def test_mcp_protocol_lifecycle(sample_docs_dir: Path) -> None:
    init_resp = handle_jsonrpc_message({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
    assert init_resp is not None
    assert init_resp["result"]["serverInfo"]["name"] == "docpack"

    list_resp = handle_jsonrpc_message({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    assert list_resp is not None
    tool_names = {t["name"] for t in list_resp["result"]["tools"]}
    assert {"convert_file", "pack_directory", "estimate_tokens"} == tool_names
    for tool in list_resp["result"]["tools"]:
        annotations = tool["annotations"]
        assert annotations["readOnlyHint"] is True
        assert annotations["destructiveHint"] is False
        assert annotations["idempotentHint"] is True
        assert annotations["openWorldHint"] is False

    call_resp = handle_jsonrpc_message(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {
                "name": "convert_file",
                "arguments": {"path": str(sample_docs_dir / "brief.docx")},
            },
        }
    )
    assert call_resp is not None
    assert call_resp["result"]["isError"] is False
    payload = json.loads(call_resp["result"]["content"][0]["text"])
    assert "Project Alpha Brief" in payload["markdown"]


def test_mcp_cli_stdout_only_contains_jsonrpc() -> None:
    messages = [
        {"jsonrpc": "2.0", "id": 1, "method": "initialize"},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
    ]
    command_input = "".join(json.dumps(message) + "\n" for message in messages)
    result = subprocess.run(
        [sys.executable, "-m", "docpack", "mcp"],
        input=command_input,
        capture_output=True,
        check=True,
        text=True,
        timeout=15,
    )

    init, tools = [json.loads(line) for line in result.stdout.splitlines()]
    assert init["id"] == 1
    assert init["result"]["serverInfo"]["name"] == "docpack"
    assert tools["id"] == 2
    assert {tool["name"] for tool in tools["result"]["tools"]} == {
        "convert_file",
        "estimate_tokens",
        "pack_directory",
    }


def test_cli_pack_refuses_partial_stdout(tmp_path: Path) -> None:
    source = tmp_path / "input.txt"
    source.write_text("alpha " * 200 + "END_SENTINEL", encoding="utf-8")
    args = ["pack", str(source), "--no-clean"]
    split_args = [*args, "--max-tokens", "40"]
    runner = CliRunner()

    rejected = runner.invoke(main, split_args)
    assert rejected.exit_code != 0
    assert rejected.stdout == ""
    assert "-o <directory>" in rejected.stderr
    assert "--json" in rejected.stderr

    unsplit = runner.invoke(main, args)
    assert unsplit.exit_code == 0
    assert "END_SENTINEL" in unsplit.stdout

    as_json = runner.invoke(main, [*split_args, "--json"])
    assert as_json.exit_code == 0
    assert json.loads(as_json.stdout)["chunk_count"] > 1
    assert "END_SENTINEL" in as_json.stdout

    output_dir = tmp_path / "chunks"
    on_disk = runner.invoke(main, [*split_args, "-o", str(output_dir)])
    assert on_disk.exit_code == 0
    chunks = sorted(output_dir.glob("chunk_*.md"))
    assert len(chunks) > 1
    assert "END_SENTINEL" in chunks[-1].read_text(encoding="utf-8")
